"""In-process synthetic record workload. NOT a network protocol or payment gateway."""
import platform
import time
import json
import numpy as np
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.asymmetric import ed25519,x25519,mlkem,mldsa
from cryptography.exceptions import InvalidSignature, InvalidTag
from .evidence import canonical

AAD=b"QPay-Quorum/v2/isolated-synthetic-record"
MODES=("classical","pqc")

def derive(secret):
    return HKDF(algorithm=hashes.SHA256(),length=32,salt=None,info=AAD).derive(secret)

class Harness:
    """Pinned signing and cached recipient public keys; both endpoints in one process."""
    def __init__(self,mode):
        if mode not in MODES:raise ValueError("unsupported mode")
        self.mode=mode
        self.signer=ed25519.Ed25519PrivateKey.generate() if mode=="classical" else mldsa.MLDSA65PrivateKey.generate()
        self.recipient=x25519.X25519PrivateKey.generate() if mode=="classical" else mlkem.MLKEM768PrivateKey.generate()
        self.pub=self.signer.public_key()
        self.recipient_pub=self.recipient.public_key()
        self.seen=set()
        self.sender_aead=self.recipient_aead=None

    def session(self):
        if self.mode=="classical":
            ephemeral=x25519.X25519PrivateKey.generate()
            a=ephemeral.exchange(self.recipient_pub)
            public=ephemeral.public_key()
            b=self.recipient.exchange(public)
            wire=len(public.public_bytes_raw())
        else:
            a,ct=self.recipient_pub.encapsulate()
            b=self.recipient.decapsulate(ct)
            wire=len(ct)
        assert a==b
        self.sender_aead=AESGCM(derive(a));self.recipient_aead=AESGCM(derive(b))
        return wire

    @staticmethod
    def record(sequence):
        return canonical({"currency":"USD","amount_minor":100+(sequence%1000),"record_id":sequence,
                          "sender":"test-sender","recipient":"test-recipient","schema":"synthetic-v2"})

    def protect(self,sequence):
        payload=self.record(sequence);sig=self.signer.sign(payload)
        # In-process framing: 2-byte signature length followed by signature and payload.
        message=len(sig).to_bytes(2,"big")+sig+payload
        nonce=sequence.to_bytes(12,"big")
        return nonce+self.sender_aead.encrypt(nonce,message,AAD)

    def accept(self,packet):
        nonce,encrypted=packet[:12],packet[12:]
        message=self.recipient_aead.decrypt(nonce,encrypted,AAD)
        n=int.from_bytes(message[:2],"big");sig,payload=message[2:2+n],message[2+n:]
        self.pub.verify(sig,payload)
        body=json.loads(payload)
        if body["recipient"]!="test-recipient" or body["record_id"]!=int.from_bytes(nonce,"big"):
            raise ValueError("record binding")
        if body["record_id"] in self.seen:raise ValueError("duplicate")
        self.seen.add(body["record_id"])
        return body

def checks():
    out=[]
    for mode in MODES:
        h=Harness(mode);h.session();packet=h.protect(1);assert h.accept(packet)["record_id"]==1
        for name,change,exc in [
            ("replay",lambda: h.accept(packet),ValueError),
            ("ciphertext alteration",lambda: h.accept(packet[:-1]+bytes([packet[-1]^1])),InvalidTag),
            ("wrong session",lambda: (h.session(),h.accept(packet)),InvalidTag)]:
            try:change()
            except exc:out.append({"mode":mode,"case":name,"pass":True})
            else:raise AssertionError(name)
        # Authenticated ciphertext with changed payload but old signature (isolates signature check).
        h.session();good=h.record(2);sig=h.signer.sign(good);nonce=(2).to_bytes(12,"big")
        forged=len(sig).to_bytes(2,"big")+sig+h.record(3)
        try:h.accept(nonce+h.sender_aead.encrypt(nonce,forged,AAD))
        except InvalidSignature:out.append({"mode":mode,"case":"signature alteration","pass":True})
        else:raise AssertionError("signature accepted")
    return out

def benchmark(n=300,repeats=3):
    if n<10 or repeats<1:raise ValueError("sample range")
    rows=[]
    for rep in range(repeats):
        for batch in (1,10,100):
            for mode in (MODES if rep%2==0 else MODES[::-1]):
                h=Harness(mode);h.session()
                for i in range(20):
                    assert h.accept(h.protect(i))["record_id"]==i
                samples=[];sizes=[]
                for i in range(n):
                    seq=i+20;t0=time.perf_counter_ns()
                    key_bytes=h.session() if i%batch==0 else 0
                    packet=h.protect(seq);assert h.accept(packet)["record_id"]==seq
                    samples.append((time.perf_counter_ns()-t0)/1000)
                    sizes.append(key_bytes+len(packet))
                rows.append({"replicate":rep,"batch":batch,"mode":mode,"samples_us":samples,"bytes":sizes})
    return {"environment":{"python":platform.python_version(),"system":platform.platform()},
            "records_per_run":n,"replicates":repeats,"runs":rows,
            "total_records":len(rows)*n,"checks":checks()}

def queue(samples,rate,n=20000,seed=0):
    """Finite-horizon single server FCFS. Resampling local measured service times."""
    rng=np.random.default_rng(seed)
    s=rng.choice(np.asarray(samples)/1e6,size=n,replace=True)
    a=rng.exponential(1/rate,size=n)
    arrivals=np.cumsum(a);finish=0.;wait=[]
    for arrival,service in zip(arrivals,s):
        start=max(arrival,finish);wait.append(start-arrival);finish=start+service
    burn=n//10;w=np.asarray(wait)[burn:];sojourn=w+s[burn:]
    mu=float(np.mean(np.asarray(samples)/1e6));m2=float(np.mean((np.asarray(samples)/1e6)**2))
    rho=rate*mu
    return {"utilization":rho,"p95_sojourn_ms":float(np.quantile(sojourn,.95)*1000),
            "mean_wait_ms":float(w.mean()*1000),
            "analytic_mean_wait_ms":float(rate*m2/(2*(1-rho))*1000) if rho<1 else None,
            "arrival_rate":rate,"stable_proxy":bool(rho<1)}

def summarize(raw):
    summary=[];q=[]
    for mode in MODES:
        for batch in (1,10,100):
            select=[r for r in raw["runs"] if (r["mode"],r["batch"])==(mode,batch)]
            samples=[v for r in select for v in r["samples_us"]]
            sizes=[v for r in select for v in r["bytes"]]
            summary.append({"mode":mode,"batch":batch,"n":len(samples),
                            "median_us":float(np.median(samples)),"mean_us":float(np.mean(samples)),
                            "p95_us":float(np.quantile(samples,.95)),"mean_bytes":float(np.mean(sizes))})
            for rate in (100,300,600,1000):
                for seed in (0,1,2):
                    q.append({"mode":mode,"batch":batch,"seed":seed,**queue(samples,rate,seed=seed)})
    return summary,q
