import math

def process_transactions(initial_balances, transactions):
    balances = dict(initial_balances)
    accepted, rejected = [], []
    processed_ids = set()
    originals = {}
    refunded = set()
    for tr in transactions:
        tid = tr.get("id")
        if not isinstance(tid, str) or not tid:
            rejected.append(tid)
            continue
        if tid in processed_ids:
            rejected.append(tid)
            continue
        processed_ids.add(tid)
        ttype = tr.get("type")
        if ttype == "deposit":
            acc = tr.get("account")
            amt = tr.get("amount")
            if acc not in balances or not isinstance(amt,(int,float)) or isinstance(amt,bool) or not math.isfinite(amt) or amt<=0:
                rejected.append(tid); continue
            balances[acc] += amt
            accepted.append(tid); originals[tid]=tr
        elif ttype == "withdraw":
            acc = tr.get("account")
            amt = tr.get("amount")
            if acc not in balances or not isinstance(amt,(int,float)) or isinstance(amt,bool) or not math.isfinite(amt) or amt<=0:
                rejected.append(tid); continue
            if balances[acc] < amt:
                rejected.append(tid); continue
            balances[acc] -= amt
            accepted.append(tid); originals[tid]=tr
        elif ttype == "transfer":
            src = tr.get("from_account")
            dst = tr.get("to_account")
            amt = tr.get("amount")
            if src not in balances or dst not in balances or not isinstance(amt,(int,float)) or isinstance(amt,bool) or not math.isfinite(amt) or amt<=0:
                rejected.append(tid); continue
            if balances[src] < amt:
                rejected.append(tid); continue
            balances[src] -= amt; balances[dst] += amt
            accepted.append(tid); originals[tid]=tr
        elif ttype == "refund":
            orig_id = tr.get("original_transaction_id")
            orig = originals.get(orig_id)
            if not orig or orig.get("type") == "refund" or orig_id in refunded:
                rejected.append(tid); continue
            ok = True
            temp = balances.copy()
            otype = orig.get("type")
            if otype == "deposit":
                acc = orig.get("account")
                amt = orig.get("amount")
                temp[acc] -= amt
                if temp[acc] < 0: ok = False
            elif otype == "withdraw":
                acc = orig.get("account")
                amt = orig.get("amount")
                temp[acc] += amt
            elif otype == "transfer":
                src = orig.get("from_account")
                dst = orig.get("to_account")
                amt = orig.get("amount")
                temp[src] += amt
                temp[dst] -= amt
                if temp[dst] < 0: ok = False
            else:
                ok = False
            if not ok:
                rejected.append(tid); continue
            balances = temp
            accepted.append(tid); refunded.add(orig_id)
        else:
            rejected.append(tid)
    return {"balances":balances,"accepted":accepted,"rejected":rejected}
