import math

def process_transactions(initial_balances, transactions):
    balances = initial_balances.copy()
    accepted, rejected = [], []
    seen, refunded = set(), set()
    originals = {}

    def valid_amount(a):
        return isinstance(a,(int,float)) and not isinstance(a,bool) and a>0 and math.isfinite(a)

    for tx in transactions:
        tid = tx.get("id")
        if not tid or not isinstance(tid,str) or tid in seen:
            rejected.append(tid if tid else "")
            continue
        seen.add(tid)
        typ = tx.get("type")
        if typ=="deposit":
            acc, amt = tx.get("account"), tx.get("amount")
            if acc not in balances or not valid_amount(amt):
                rejected.append(tid); continue
            balances[acc] += amt
            accepted.append(tid); originals[tid]=tx
        elif typ=="withdraw":
            acc, amt = tx.get("account"), tx.get("amount")
            if acc not in balances or not valid_amount(amt) or balances[acc]<amt:
                rejected.append(tid); continue
            balances[acc] -= amt
            accepted.append(tid); originals[tid]=tx
        elif typ=="transfer":
            src, dst, amt = tx.get("from_account"), tx.get("to_account"), tx.get("amount")
            if src not in balances or dst not in balances or not valid_amount(amt) or balances[src]<amt:
                rejected.append(tid); continue
            balances[src]-=amt; balances[dst]+=amt
            accepted.append(tid); originals[tid]=tx
        elif typ=="refund":
            orig_id = tx.get("original_transaction_id")
            if not orig_id or orig_id not in originals or orig_id in refunded:
                rejected.append(tid); continue
            orig = originals[orig_id]
            if orig.get("type")=="refund":
                rejected.append(tid); continue
            ok = True
            if orig.get("type")=="deposit":
                acc, amt = orig.get("account"), orig.get("amount")
                if balances[acc]-amt<0: ok=False
            elif orig.get("type")=="withdraw":
                acc, amt = orig.get("account"), orig.get("amount")
                # reversing adds money, always ok
                pass
            elif orig.get("type")=="transfer":
                src, dst, amt = orig.get("from_account"), orig.get("to_account"), orig.get("amount")
                if balances[dst]-amt<0: ok=False
            else:
                ok=False
            if not ok:
                rejected.append(tid); continue
            # apply reversal
            if orig.get("type")=="deposit":
                balances[acc]-=amt
            elif orig.get("type")=="withdraw":
                balances[acc]+=amt
            elif orig.get("type")=="transfer":
                balances[src]+=amt; balances[dst]-=amt
            accepted.append(tid); refunded.add(orig_id)
        else:
            rejected.append(tid)
    return {"balances":balances,"accepted":accepted,"rejected":rejected}
