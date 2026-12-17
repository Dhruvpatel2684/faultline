# Reconcile the print shop's invoice export

The bindery sells stock by the sheet and credits returns on the same invoice.
Statements sometimes differ from the sum of the posted lines by a penny.
Some small orders disappear entirely. Restore the posting contract in /app.

Run `python -I /app/post.py < /app/sample.json` from /app. The grader calls
that command with a fresh JSON invoice on stdin for each case. Each invocation
has five seconds. Valid invoices must exit 0 with empty stderr and exactly one
JSON object on stdout. Whitespace and object key order do not matter.

* The invoice identifier and each sku are nonempty strings. Keep the invoice
  unchanged. There are 1 to 200 lines in input order. Keep repeated SKUs
  separate, even on a return or a line that posts zero.
* quantity is an integer from 1 through 10000. unit_price is a signed decimal
  string with up to nine integer digits and zero to six fractional digits.
  Examples include "1", "1.005" and "-0.000123". Inputs have no currency symbols.
* Each sales posting is worth the exact unit price times its quantity, rounded
  once to the nearest cent. An exact half cent goes away from zero, including
  on refunds. Charges are credits, returns are debits.
* End with a single receivable for the exact sum of the posted cents on the
  opposite side, including when the net amount is zero. Debit and credit
  must be nonnegative decimal strings with exactly two places. Write zero
  as "0.00" on either side. Only the fields shown below are expected.
* Only valid inputs are graded. Keep the CLI and its output format.

Example input

```json
{"invoice":"INV-42","lines":[{"sku":"PAPER","quantity":3,"unit_price":"1.005"}]}
```

Expected output

```json
{"invoice":"INV-42","postings":[
  {"account":"sales","sku":"PAPER","debit":"0.00","credit":"3.02"},
  {"account":"receivable","sku":null,"debit":"3.02","credit":"0.00"}
]}
```
