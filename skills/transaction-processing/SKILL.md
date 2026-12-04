# Transaction Processing and State Management

## 1. Understand the requirements first

Before changing code, identify:
- Every supported transaction type.
- Required fields for each transaction.
- Validation rules.
- State changes caused by each operation.
- Conditions under which a transaction must be rejected.
- Whether operations must be atomic.
- How transaction history affects later operations.

Do not assume that similar operations have identical validation rules.

## 2. Protect the original state

- Never mutate caller-owned input data unless explicitly required.
- Create an independent working copy before processing transactions.
- Ensure rejected transactions leave all balances unchanged.
- Avoid modifying state before all relevant validation checks have passed.

## 3. Validate data carefully

For monetary amounts:
- Accept only explicitly supported numeric types.
- Reject booleans even though Python treats bool as a subclass of int.
- Reject zero and negative values when strictly positive amounts are required.
- Reject NaN and positive or negative infinity.
- Reject strings, None, and other unsupported types.

Validate account existence and transaction structure before accessing or modifying balances.

## 4. Preserve transaction ordering

Process transactions sequentially in their original order.

Later transactions must observe the state produced by earlier accepted transactions.

Track transaction IDs and reject duplicates without applying their effects.

## 5. Make operations atomic

For transfers:
- Validate both source and destination accounts.
- Validate the amount.
- Check sufficient funds.
- Only then apply both balance changes.

Never debit one account if the corresponding credit cannot be completed.

For every rejected transaction, preserve the state that existed immediately before it.

## 6. Handle refunds as inverse operations

Maintain a record of accepted original transactions.

A refund should:
- Reference an accepted original transaction.
- Never reference another refund.
- Be allowed only once per original transaction.
- Reverse the original operation correctly.
- Be rejected if its reversal would produce an invalid balance.

Deposit reversal: subtract from the credited account.

Withdrawal reversal: add back to the debited account.

Transfer reversal: debit the original destination and credit the original source.

Validate the entire reversal before changing any balance.

## 7. Keep bookkeeping consistent

Maintain separate structures for:
- IDs already encountered.
- Successfully accepted original transactions.
- Original transactions already refunded.
- Accepted transaction IDs.
- Rejected transaction IDs.

Do not record a rejected transaction as an accepted original transaction.

## 8. Test systematically

After implementation, test:
- Normal operation for every transaction type.
- Missing accounts and malformed inputs.
- Zero, negative, boolean, non-finite, and non-numeric amounts.
- Insufficient funds.
- Duplicate transaction IDs.
- Transfers with invalid destinations.
- Refunds of each supported original transaction type.
- Repeated refunds.
- Refunds of rejected transactions and refunds.
- Transaction ordering.
- Input immutability.
- Floating-point amounts.

Run the supplied test suite. Fix failures based on their underlying causes rather than adding special cases for individual tests.

## 9. Prefer simple, auditable changes

Preserve the required function signature and return structure.

Avoid unnecessary abstractions. Keep validation, state changes, and bookkeeping easy to inspect.

Do not claim success until the tests have actually passed.
