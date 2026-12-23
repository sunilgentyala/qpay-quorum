"""Research schema, not a CycloneDX conformance assertion."""
import hashlib
from pathlib import Path
from .evidence import digest


def inventories(instance):
    here = Path(__file__).resolve().parent
    roles = {"inventory":"bom.py","verification":"evidence.py","planning":"model.py",
             "evaluation":"experiment.py"}
    ai = {"schema":"qpay-aibom-v1","implementation":"deterministic bounded agents",
          "model":None,"training_data":None,"external_tools":[],
          "agents":[{"id":role,"code_sha256":hashlib.sha256((here/file).read_bytes()).hexdigest(),
                     "file":file,"permission":"offline read-only; propose or attest"}
                    for role,file in roles.items()],
          "dependencies":[{"agent": "inventory", "assets":["fraud-agent-link","fraud-agent-attestation","audit-attestation"]},
                          {"agent":"verification","assets":["fraud-agent-attestation","audit-attestation"]}]}
    pqc = {"schema":"qpay-pqcbom-v1","definition":"research extension inspired by CycloneDX CBOM",
           "aibom_sha256":digest(ai),"assets":[{**a,"current":"X25519" if a["kind"]=="kem" else "Ed25519",
           "target":"ML-KEM-768" if a["kind"]=="kem" else "ML-DSA-65"} for a in instance["assets"]],
           "flows":instance["flows"],"scope":"synthetic only", "seed":instance["seed"]}
    return ai,pqc
