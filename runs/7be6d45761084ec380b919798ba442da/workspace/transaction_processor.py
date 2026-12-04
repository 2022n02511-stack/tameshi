import math

def process_transactions(initial_balances, transactions):
    balances = initial_balances.copy()
    accepted, rejected = [], []
    seen, refunded = set(), set()
    accepted_tx = {}
    for tx in transactions:
        tid = tx.get("id")
        if not isinstance(tid, str) or not tid or tid in seen:
            rejected.append(tid)
            continue
        seen.add(tid)
        typ = tx.get("type")
        # helper to validate amount
        def ok_amount(a):
            return (isinstance(a, (int, float)) and not isinstance(a, bool)
                    and a>0 and math.isfinite(a))
        if typ=="deposit":
            acc = tx.get("account")
            amt = tx.get("amount")
            if acc not in balances or not ok_amount(amt):
                rejected.append(tid); continue
            balances[acc]+=amt
            accepted.append(tid); accepted_tx[tid]=tx
        elif typ=="withdraw":
            acc = tx.get("account")
            amt = tx.get("amount")
            if acc not in balances or not ok_amount(amt):
                rejected.append(tid); continue
            if balances[acc]>=amt:
                balances[acc]-=amt
                accepted.append(tid); accepted_tx[tid]=tx
            else:
                rejected.append(tid)
        elif typ=="transfer":
            src = tx.get("from_account")
            dst = tx.get("to_account")
            amt = tx.get("amount")
            if src not in balances or dst not in balances or not ok_amount(amt):
                rejected.append(tid); continue
            if balances[src]>=amt:
                balances[src]-=amt; balances[dst]+=amt
                accepted.append(tid); accepted_tx[tid]=tx
            else:
                rejected.append(tid)
        elif typ=="refund":
            oid = tx.get("original_transaction_id")
            if oid not in accepted_tx or oid in refunded:
                rejected.append(tid); continue
            orig = accepted_tx[oid]
            if orig.get("type")=="refund":
                rejected.append(tid); continue
            amt = orig.get("amount")
            if not ok_amount(amt):
                rejected.append(tid); continue
            # reverse logic
            if orig.get("type")=="deposit":
                acc=orig.get("account")
                if balances.get(acc,0)<amt:
                    rejected.append(tid); continue
                balances[acc]-=amt
            elif orig.get("type")=="withdraw":
                acc=orig.get("account")
                balances[acc]+=amt
            else: # transfer
                src=orig.get("from_account")
                dst=orig.get("to_account")
                if balances.get(dst,0)<amt:
                    rejected.append(tid); continue
                balances[src]+=amt; balances[dst]-=amt
            accepted.append(tid); refunded.add(oid)
        else:
            rejected.append(tid)
    return {"balances":balances,"accepted":accepted,"rejected":rejected}
