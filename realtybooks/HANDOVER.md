# RealtyBooks implementation checkpoint

Live: https://jangfox136.github.io/bundang-suji-report/realtybooks/

Verified on 2026-12-02: all 209 official apartment identifiers map to 181 management-unit books, covering 18 legal and 22 administrative dongs. All 181 books have sourced coordinates and source floor-plan access. Exact private-area plans are available for 179 books (2,684 exact-area image records). Two books additionally use clearly labeled source type sheets where precise decimal-area matching is unverified; never assign these sheets to a numeric area. No book lacks a source plan.

The 2006–2026 official sale exports contain 110,555 rows, all mapped. Public resident samples cover 171 books. KB type records cover 168 books (1,045 records) with separate sale/lease/rent registration counts and source links. Individual asking-price observations remain partial: 137 observations in 58 books. All-portal listing and discussion completeness is NOT established. Do not present provider counts as unique homes or current asking prices.

The release passed data validation, numeric and source parser tests, registry identity regressions, and 951 route/interaction checks including dark mode and source-type sheets. Visual browser QA remains pending because the native browser connection was unavailable. The standalone HTML includes local source images; externally linked plans still need internet.

Official operator collectors: collect_lh_plans.py, collect_rental_extra.py, collect_hayan_plan.py (PyMuPDF required). Operator source snapshots and image assets are included. Hayan's unmodified image sheet is credited under CC BY-NC-ND. The wrong LH attachment file 29622765 (labeled Mokryeon, showing Cheongsol 31.50) is explicitly excluded. Correct Mokryeon imagery comes from page 27 of official file 67584339; requiring the named complex heading prevents the following Hansol page from overwriting it.

The manual Refresh RealtyBooks public data workflow refreshes RTMS, Daangn, Hogangnono and KB records and validates before deployment. No credentials or service keys are stored. Resident text and identities are not retained. KB listing routes marked login-required were not used; Naver hosts timed out in the public collector environment. Preserve truthful coverage while investigating other legitimate public sources. Do not overwrite the root listing report when publishing the realtybooks subtree.

Design update: neighborhood-first home with 22 actual administrative polygons, keyboard/click navigation, hover enlargement, full village marker labels scaling with zoom. Overview/listing/source prose condensed with strong emphasis and collapsible source/survey detail. Full route and interaction checks passed before publication.
