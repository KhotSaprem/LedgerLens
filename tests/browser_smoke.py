"""Run against a live LedgerLens stack. Uses a new disposable browser workspace."""

import os
from playwright.sync_api import sync_playwright, expect


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=os.getenv("BROWSER_CHANNEL") or None)
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto(os.environ.get("LEDGER_URL", "http://127.0.0.1:8080"))
        page.get_by_role("button", name="Explore Demo").click()
        expect(page.get_by_role("heading", name="bank · completed")).to_be_visible(
            timeout=90000
        )
        page.get_by_role("button", name="Executive Dashboard").click()
        expect(page.get_by_text("INR -965.00", exact=True)).to_be_visible()
        page.get_by_text("What-if simulator",exact=True).click()
        page.get_by_label("Revenue change (%)").fill("10")
        page.get_by_role("button",name="Calculate scenario").click()
        expect(page.get_by_text("Projected net -785.00",exact=False)).to_be_visible()
        page.emulate_media(media="print")
        expect(page.get_by_role("heading",name="LedgerLens financial intelligence report")).to_be_visible()
        assert page.pdf().startswith(b"%PDF")
        page.emulate_media(media="screen")
        page.get_by_label("Currency").select_option("USD")
        expect(page.get_by_text("USD 120.00", exact=True).first).to_be_visible()
        page.get_by_label("Currency").select_option("INR")
        page.get_by_role("button", name="Risk and Intelligence Centre").click()
        page.get_by_role(
            "button", name="Inspect transaction 1", exact=True
        ).first.click()
        expect(page.get_by_text("Page 1 · 1 records")).to_be_visible()
        page.get_by_role("button", name="Clear evidence filter").click()
        page.get_by_label("Merchant or reference").fill("NOV-2")
        expect(page.get_by_role("cell", name="NOV-2")).to_be_visible()
        with page.expect_download() as exported:
            page.get_by_text("Export filtered CSV").click()
        assert "NOV-2" in exported.value.path().read_text()
        page.get_by_role("button", name="Data Quality Centre").click()
        with page.expect_download() as rejected:
            page.get_by_role(
                "link", name="Download bank rejection report", exact=False
            ).click()
        assert "INVALID" in rejected.value.path().read_text()
        page.get_by_role("button", name="Data Ingestion Studio").click()
        page.get_by_label("Source", exact=True).select_option("sales")
        with page.expect_download() as template:
            page.get_by_text("Download sales template").click()
        page.get_by_label("CSV file").set_input_files(
            {
                "name": "sales.csv",
                "mimeType": "text/csv",
                "buffer": template.value.path().read_bytes(),
            }
        )
        page.get_by_role("button", name="Import file").click()
        expect(page.get_by_role("heading", name="sales · completed")).to_have_count(2,
            timeout=90000
        )
        page.reload()
        expect(page.get_by_text("INR -965.00", exact=True)).to_be_visible()
        page.get_by_role("button", name="Reset workspace").click()
        page.get_by_role("button", name="Delete my workspace").click()
        expect(page.get_by_text("Workspace cleared.")).to_be_visible()
        assert not errors, errors
        browser.close()
        print(
            "PASS: six screens, asynchronous demo and upload, filters, evidence, exports, persistence, reset"
        )


if __name__ == "__main__":
    main()
