import math

def process_transactions(initial_balances, transactions):
    balances = dict(initial_balances)
    accepted = []
    rejected = []
    seen_ids = set()
    originals = {}
    refunded = set()

    def ok_amount(a):
        return isinstance(a,(int,float)) and not isinstance(a,bool) and a>0 and math.isfinite(a)

    for tx in transactions:
        tx_id = tx.get("id")
        if not isinstance(tx_id,str) or not tx_id:
            rejected.append(tx_id)
            continue
        if tx_id in seen_ids:
            rejected.append(tx_id)
            continue
        seen_ids.add(tx_id)
        ttype = tx.get("type")
        if ttype not in {"deposit","withdraw","transfer","refund"}:
            rejected.append(tx_id)
            continue
        if ttype=="deposit":
            acc=tx.get("account")
            amt=tx.get("amount")
            if acc not in balances or not ok_amount(amt):
                rejected.append(tx_id)
                continue
            balances[acc]+=amt
            accepted.append(tx_id)
            originals[tx_id]=tx
        elif ttype=="withdraw":
            acc=tx.get("account")
            amt=tx.get("amount")
            if acc not in balances or not ok_amount(amt) or balances[acc]<amt:
                rejected.append(tx_id)
                continue
            balances[acc]-=amt
            accepted.append(tx_id)
            originals[tx_id]=tx
        elif ttype=="transfer":
            src=tx.get("from_account")
            dst=tx.get("to_account")
            amt=tx.get("amount")
            if src not in balances or dst not in balances or not ok_amount(amt) or balances[src]<amt:
                rejected.append(tx_id)
                continue
            balances[src]-=amt
            balances[dst]+=amt
            accepted.append(tx_id)
            originals[tx_id]=tx
        else:  # refund
            oid=tx.get("original_transaction_id")
            if oid not in originals or oid in refunded:
                rejected.append(tx_id)
                continue
            orig=originals[oid]
            otype=orig.get("type")
            oamt=orig.get("amount")
            if otype=="deposit":
                acc=orig.get("account")
                if balances[acc]<oamt:
                    rejected.append(tx_id)
                    continue
                balances[acc]-=oamt
            elif otype=="withdraw":
                acc=orig.get("account")
                balances[acc]+=oamt
            else:  # transfer
                src=orig.get("from_account")
                dst=orig.get("to_account")
                if balances[dst]<oamt:
                    rejected.append(tx_id)
                    continue
                balances[dst]-=oamt
                balances[src]+=oamt
            accepted.append(tx_id)
            refunded.add(oid)
    return {"balances":balances,"accepted":accepted,"rejected":rejected}
