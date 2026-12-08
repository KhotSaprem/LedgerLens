# Two-minute demonstration

1. Open the full-stack dashboard and press **Explore Demo**. Pipeline Monitor shows the synthetic bank import. Open its stage history and counts: 14 input, 13 accepted, 12 loaded, one duplicate and one rejection.
2. Open Data Quality Centre. Across all three demo jobs, accepted/input is 16/17 (94.1%). Download the rejection CSV and inspect line 15: its amount is "missing".
3. On Executive Dashboard, INR net is −965.00. Filter 2025-11-01 through 2025-11-30 to see −1,850.00. Switch to USD to see 120.00 of revenue. Clear dates and restore INR.
4. Open Risk and Intelligence Centre. NOV-1 and NOV-2 are distinct references for INR 600 to Paper Supply one day apart. Use the evidence buttons. The exact repeated NOV-2 row was skipped during ingestion. October materials spend was INR 615 and November was INR 2,150.
5. Open Transaction Explorer, clear any evidence filter, search NOV-2 and export the matching record. Repeat Explore Demo to see its original receipt. Reset workspace to clear this browser's data.
