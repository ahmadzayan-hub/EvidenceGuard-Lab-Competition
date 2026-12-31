"""Real Chromium smoke test. Install playwright and Chromium separately to run.

python browser_smoke.py http://127.0.0.1:8000
"""
import json
import sys
from playwright.sync_api import sync_playwright, expect


def main(url):
    failures = []
    checks = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.on('pageerror', lambda error: failures.append(str(error)))
        response = page.goto(url, wait_until='networkidle')
        assert response and response.status == 200
        expect(page.locator('#sources tr')).to_have_count(3)
        for value, accepted in [('97.2',True), ('98',False),
                                ('97.200000000000001',False), ('٩٧.٢',False),
                                ('9.72e1',True)]:
            page.locator('[name=value]').fill(value)
            page.get_by_role('button', name='Verify evidence', exact=True).click()
            expect(page.locator('#result')).to_contain_text('ACCEPTED' if accepted else 'REJECTED')
            checks.append('claim:'+value)
        page.locator('#run').click()
        expect(page.locator('#scores')).to_contain_text('100 / 100')
        checks.append('browser_benchmark')
        for button, correct in [('trace-correct',True), ('trace-incorrect',False)]:
            page.locator('#'+button).click()
            expect(page.locator('#trace-summary')).to_contain_text('JSON format: PASS')
            expect(page.locator('#trace-summary')).to_contain_text('Task correctness: '+('PASS' if correct else 'FAIL'))
            expect(page.locator('#trace-summary')).to_contain_text('Hosted: UNVERIFIED')
            report = json.loads(page.locator('#trace-details').inner_text())
            assert report['capture_valid'] and len(report['spans']) == 4
            checks.append(button)
        delayed = []
        page.route('**/episode_trace.json', lambda route: delayed.append(route))
        page.locator('#trace-correct').click()
        page.locator('#trace-incorrect').click()
        expect(page.locator('#trace-summary')).to_contain_text('Task correctness: FAIL')
        assert len(delayed) == 1
        delayed[0].continue_()
        page.wait_for_load_state('networkidle')
        expect(page.locator('#trace-summary')).to_contain_text('Task correctness: FAIL')
        checks.append('latest_trace_selection_wins')
        page.unroute('**/episode_trace.json')
        page.set_viewport_size({'width':390,'height':844})
        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
        checks.append('mobile_no_horizontal_overflow')
        assert not failures, failures
        browser.close()
    print(json.dumps({'url':url,'checks_passed':len(checks),'checks':checks,
                      'page_errors':failures,'browser':'Chromium','synthetic':True}, indent=2))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv)>1 else 'http://127.0.0.1:8000')
