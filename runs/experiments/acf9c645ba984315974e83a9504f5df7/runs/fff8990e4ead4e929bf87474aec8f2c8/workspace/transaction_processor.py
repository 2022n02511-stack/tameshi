import math

def process_transactions(initial_balances, transactions):
    balances = initial_balances.copy()
    accepted = []
    rejected = []
    processed_ids = set()
    original_transactions = {}
    refunded = set()

    def is_valid_amount(v):
        return isinstance(v,(int,float)) and not isinstance(v,bool) and v>0 and math.isfinite(v)

    for tx in transactions:
        txid = tx.get("id")
        if not isinstance(txid,str) or not txid:
            rejected.append(txid)
            continue
        if txid in processed_ids:
            rejected.append(txid)
            continue
        processed_ids.add(txid)
        ttype = tx.get("type")
        if ttype=="deposit":
            acc = tx.get("account")
            amt = tx.get("amount")
            if acc not in balances or not is_valid_amount(amt):
                rejected.append(txid)
                continue
            balances[acc] += amt
            accepted.append(txid)
            original_transactions[txid] = tx
        elif ttype=="withdraw":
            acc = tx.get("account")
            amt = tx.get("amount")
            if acc not in balances or not is_valid_amount(amt):
                rejected.append(txid)
                continue
            if balances[acc] >= amt:
                balances[acc] -= amt
                accepted.append(txid)
                original_transactions[txid] = tx
            else:
                rejected.append(txid)
        elif ttype=="transfer":
            src = tx.get("from_account")
            dst = tx.get("to_account")
            amt = tx.get("amount")
            if src not in balances or dst not in balances or not is_valid_amount(amt):
                rejected.append(txid)
                continue
            if balances[src] >= amt:
                balances[src] -= amt
                balances[dst] += amt
                accepted.append(txid)
                original_transactions[txid] = tx
            else:
                rejected.append(txid)
        elif ttype=="refund":
            orig_id = tx.get("original_transaction_id")
            if not isinstance(orig_id,str) or not orig_id:
                rejected.append(txid)
                continue
            if orig_id not in original_transactions or orig_id in refunded:
                rejected.append(txid)
                continue
            orig = original_transactions[orig_id]
            if orig.get("type")=="refund":
                rejected.append(txid)
                continue
            # simulate reverse
            ok = True
            if orig.get("type")=="deposit":
                acc = orig.get("account")
                amt = orig.get("amount")
                if balances[acc] < amt:
                    ok = False
            elif orig.get("type")=="withdraw":
                # refund of withdraw: credit account, always ok
                pass
            elif orig.get("type")=="transfer":
                src = orig.get("from_account")
                dst = orig.get("to_account")
                amt = orig.get("amount")
                if balances[dst] < amt:
                    ok = False
            if not ok:
                rejected.append(txid)
                continue
            # apply reverse
            if orig.get("type")=="deposit":
                balances[orig.get("account")] -= orig.get("amount")
            elif orig.get("type")=="withdraw":
                balances[orig.get("account")] += orig.get("amount")
            elif orig.get("type")=="transfer":
                balances[orig.get("from_account")] += orig.get("amount")
                balances[orig.get("to_account")] -= orig.get("amount")
            accepted.append(txid)
            refunded.add(orig_id)
        else:
            rejected.append(txid)
    return {"balances":balances,"accepted":accepted,"rejected":rejected}
