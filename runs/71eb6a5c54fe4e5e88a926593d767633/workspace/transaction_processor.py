import math

def process_transactions(initial_balances, transactions):
    balances = dict(initial_balances)
    accepted, rejected = [], []
    seen_ids = set()
    originals = {}
    refunded = set()
    def valid_amount(v):
        return isinstance(v,(int,float)) and not isinstance(v,bool) and v>0 and math.isfinite(v)
    for t in transactions:
        tid = t.get("id")
        if not tid or not isinstance(tid,str):
            rejected.append(tid)
            continue
        if tid in seen_ids:
            rejected.append(tid)
            continue
        seen_ids.add(tid)
        typ = t.get("type")
        if typ=="deposit":
            acc=t.get("account")
            amt=t.get("amount")
            if acc not in balances or not valid_amount(amt):
                rejected.append(tid)
                continue
            balances[acc]+=amt
            accepted.append(tid)
            originals[tid]=t
        elif typ=="withdraw":
            acc=t.get("account")
            amt=t.get("amount")
            if acc not in balances or not valid_amount(amt):
                rejected.append(tid)
                continue
            if balances[acc]>=amt:
                balances[acc]-=amt
                accepted.append(tid)
                originals[tid]=t
            else:
                rejected.append(tid)
        elif typ=="transfer":
            src=t.get("from_account")
            dst=t.get("to_account")
            amt=t.get("amount")
            if src not in balances or dst not in balances or not valid_amount(amt):
                rejected.append(tid)
                continue
            if balances[src]>=amt:
                balances[src]-=amt
                balances[dst]+=amt
                accepted.append(tid)
                originals[tid]=t
            else:
                rejected.append(tid)
        elif typ=="refund":
            oid=t.get("original_transaction_id")
            if oid in refunded or oid not in originals:
                rejected.append(tid)
                continue
            orig=originals[oid]
            if orig.get("type")=="refund":
                rejected.append(tid)
                continue
            oacc=orig.get("account")
            ofrom=orig.get("from_account")
            ot=orig.get("to_account")
            oamt=orig.get("amount")
            if not valid_amount(oamt):
                rejected.append(tid)
                continue
            if orig.get("type")=="deposit":
                if balances[oacc]-oamt<0:
                    rejected.append(tid)
                    continue
                balances[oacc]-=oamt
            elif orig.get("type")=="withdraw":
                balances[oacc]+=oamt
            elif orig.get("type")=="transfer":
                if balances[ot]-oamt<0:
                    rejected.append(tid)
                    continue
                balances[ot]-=oamt
                balances[ofrom]+=oamt
            accepted.append(tid)
            refunded.add(oid)
        else:
            rejected.append(tid)
    return {"balances":balances,"accepted":accepted,"rejected":rejected}
