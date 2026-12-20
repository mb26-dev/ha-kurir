# Shop mail fixtures

Real Lazada, Shopee and AliExpress (Thailand) notification mails, converted to text and anonymised:
names, addresses, phone numbers and e-mail addresses are replaced by `XXX`. Order and tracking
numbers are kept because the parser tests need them.

Each file: `sender`, `subject`, `received`, `text` and `expect` (`order_numbers`, `status`,
`tracking_numbers`, `items` – an item matches when the parsed name starts with the expected text).

New countries: add mails the same way (one JSON file per mail, anonymised) and the parser tests
pick them up automatically.
