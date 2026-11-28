# Application development acceptance checks

Perform these on the isolated Neon development branch. Record actual results,
not just expected values, for the individually authored final report and video.

| Check | Expected outcome |
| --- | --- |
| Baseline read-only mode | All eight pages load; request/staffing edit forms hidden |
| Same endpoint guard | Write mode rejects baseline endpoint even if pooled/direct variants differ |
| Development mode | All views use the separate development branch |
| Create request | Draft appears in table; selected preferences have correct ranks |
| Read/search | Newly created request can be found by identifier |
| Update request | Changed price and preferences persist after refresh |
| Pending uniqueness | Second pending request for same resident rejected; no partial preference inserts |
| Cancel and delete | App-created cancelled/draft request disappears; dependent preferences cascade |
| Invalid date / budget | Validation message, no write |
| Create staffing | Valid nonoverlapping assignment persists and coverage reflects effective date |
| Overlapping RA | PostgreSQL rejects conflicting active assignment |
| Deactivate staffing | Coverage changes when no other active RA covers that floor |
| Demand report | Distinct eligible beds; zero-match preferences remain visible |
| Transfer preview | Shows proposed changes or explains why invalid; no assignment writes |
| Baseline unchanged | Switch back to baseline and confirm original results |

For the demonstration, create a disposable draft, find it, modify it, delete it
and show it is gone. Capture before/after evidence. On the original seed date
expect 144 modeled beds, 34 vacant and two RA coverage gaps, assuming the data
has not been changed. Do not claim a real transfer approval until that separate
transaction is implemented and tested.

Scope: application-side request CRUD, staffing and demand analysis. No partner
work is represented as completed. Review actual code, tests, design choices
and limitations before submitting your own report.
