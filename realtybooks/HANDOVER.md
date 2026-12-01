# RealtyBooks implementation checkpoint

Live project: https://jangfox136.github.io/bundang-suji-report/realtybooks/

The checked release maps all 209 official apartment identifiers into 181 management-unit books and 18 legal-dong / 22 administrative-dong views. All 181 books have sourced coordinates. The complete 2006–2026 annual source exports contain 110,555 records, all mapped to books. Cancellation and direct-transaction rules are tested. Exact-area source floor plans are available for 170 books (1,727 linked image records), and public resident-summary samples for 171 books. Eleven remaining floor-plan gaps are rental-complex records, listed in data/audit.json. Current listing observations are provider-specific public samples, not a claim of all portal inventory.

The release passed the numeric engine, source parser, registry identity and complete book-route checks. Visual-browser verification remains pending because the computer-use session was unavailable.

Data collectors use public source documents and anonymous public exports. No service keys or login credentials are stored. Public resident texts and author identities are not retained. Manual refresh is available through the Refresh RealtyBooks public data workflow. See README.md and data/audit.json for reproducibility and exact coverage.
