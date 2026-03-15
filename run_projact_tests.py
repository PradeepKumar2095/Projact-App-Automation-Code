import pytest
import os
import webbrowser

TEST_FILE = r"D:\Automation Script\PlayWright Test\ProjactPageTest.py"
REPORT_FILE = r"D:\Automation Script\PlayWright Test\ui_report.html"

def main():
    # Ensure the directory exists
    os.makedirs(os.path.dirname(REPORT_FILE), exist_ok=True)

    # Run pytest with HTML report
    args = [
        TEST_FILE,
        f"--html={REPORT_FILE}",
        "--self-contained-html",
        "-v"
    ]
    exit_code = pytest.main(args)

    # Open the report
    if os.path.exists(REPORT_FILE):
        webbrowser.open(REPORT_FILE)
        print(f"\n{'✅ All tests passed!' if exit_code == 0 else '❌ Some tests failed.'}")
        print(f"Report opened: {REPORT_FILE}")
    else:
        print("\n⚠️ Report not generated. Check test execution or pytest-html installation.")

if __name__ == "__main__":
    main()
