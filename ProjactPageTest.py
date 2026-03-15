import os
import pytest
import pandas as pd
from datetime import datetime
from playwright.sync_api import sync_playwright
from openpyxl import load_workbook
from projact_page import ProjactPage

FILE_PATH = r"D:\Automation Script\PlayWright Test\Test_File.xlsx"
SHEET_NAME = "Sheet1"
USERNAME = os.getenv("Appuser_name")
PASSWORD = os.getenv("AppPassword")
_status_col = None


def _read_df():
    return pd.read_excel(FILE_PATH, sheet_name=SHEET_NAME)


def get_sheet_info():
    df = _read_df()
    cols = df.columns
    return df, (cols.get_loc("Type") if "Type" in cols else -1), (cols.get_loc("Search Text") if "Search Text" in cols else -1)


def get_or_create_status_col():
    global _status_col
    if _status_col:
        return _status_col
    df = _read_df()
    name = f"Status_{datetime.now():%Y%m%d_%H%M}"
    df[name] = pd.Series(dtype="string")
    df.to_excel(FILE_PATH, sheet_name=SHEET_NAME, index=False)
    _status_col = name
    return name


def update_status(row_idx, passed, col_name=None):
    col_name = col_name or get_or_create_status_col()
    try:
        wb = load_workbook(FILE_PATH)
        ws = wb[SHEET_NAME]
        headers = [c.value for c in ws[1]]
        if col_name not in headers:
            ws.cell(row=1, column=len(headers)+1, value=col_name)
            headers.append(col_name)
        col = headers.index(col_name) + 1
        ws.cell(row=row_idx + 2, column=col, value="Pass" if passed else "Fail")
        wb.save(FILE_PATH)
        wb.close()
    except Exception as e:
        print(f"[ERROR] update_status: {e}")


def find_row_by_type(df, text):
    text = text.lower()
    for i in range(len(df)):
        if text in str(df.iloc[i, 0]).lower():  # Type is first column in sheet layout
            return i
    return None


def get_task_details():
    df, type_col, search_col = get_sheet_info()
    mapping = {}
    for i in range(len(df)):
        key = str(df.iloc[i, type_col]).strip()
        if key:
            mapping[key] = str(df.iloc[i, search_col]).strip()
    return {
        "task_type": mapping.get("Task Type", ""),
        "task_description": mapping.get("Task Description", ""),
        "qa_hrs": mapping.get("QA Hrs", ""),
        "total_hrs": mapping.get("Total Hrs", ""),
        "task_hrs_req": mapping.get("Task Hrs Req", ""),
        "check_for_task_tile": mapping.get("Check for Task Tile", "")
    }


@pytest.fixture(scope="module")
def _projact_page():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, args=["--start-maximized"])
        context = browser.new_context(no_viewport=True)
        page = context.new_page()
        proj = ProjactPage(page)
        proj.login(USERNAME, PASSWORD)
        yield proj
        try:
            context.close()
            browser.close()
        except Exception as e:
            print(f"[WARN] cleanup: {e}")


class TestProjactPage:
    status_col = None

    @pytest.fixture(autouse=True, scope="class")
    def init(self):
        if not self.status_col:
            self.status_col = get_or_create_status_col()

    def test_title(self, _projact_page):
        idx = 0
        passed = True
        try:
            assert _projact_page.is_title_correct()
        except Exception as e:
            passed = False
            print(f"[FAIL] title: {e}")
        finally:
            update_status(idx, passed, self.status_col)
            if not passed:
                pytest.fail("Title validation failed")

    def test_excel_steps(self, _projact_page):
        df, type_col, search_col = get_sheet_info()
        failures = []
        for r in range(len(df)):
            stype = str(df.iloc[r, type_col]).strip().lower()
            svalue = str(df.iloc[r, search_col]).strip()
            passed = True
            try:
                if "unapproved version" in stype and svalue.lower() == "yes":
                    _projact_page.select_unapproved_checkbox()
                elif "search project" in stype:
                    _projact_page.filter_and_search(svalue, svalue)
                elif "compare" in stype and "task" in stype:
                    actual = _projact_page.get_span_text().strip()
                    if svalue.lower() not in actual.lower():
                        raise AssertionError(f"Expected '{svalue}' in '{actual}'")
                    try:
                        _projact_page.take_screenshot(fr"D:\Automation Script\PlayWright Test\compare_{r}.png")
                    except Exception:
                        pass
            except Exception as e:
                passed = False
                failures.append(f"Row {r}: {e}")
            finally:
                update_status(r, passed, self.status_col)
        if failures:
            pytest.fail("\n".join(failures))

    def test_add_new_feature(self, _projact_page):
        df, type_col, search_col = get_sheet_info()
        # determine row for update from Type column where "Task Type" entry exists
        row_idx = find_row_by_type(df, "task type") or 2
        passed = True
        try:
            data = get_task_details()
            assert data and data["task_description"], "Missing task details"
            assert _projact_page.add_new_feature(
                data["task_type"],
                data["task_description"],
                data["qa_hrs"],
                data["total_hrs"],
                data["task_hrs_req"]
            )
        except Exception as e:
            passed = False
            print(f"[ERROR] add_new_feature: {e}")
        finally:
            update_status(row_idx, passed, self.status_col)
            if not passed:
                pytest.fail("Add new feature failed")

    def test_click_task_tile(self, _projact_page):
        df, type_col, search_col = get_sheet_info()
        # find the row with "check for task tile"
        for r in range(len(df)):
            if "check for task tile" in str(df.iloc[r, type_col]).lower():
                task_desc = str(df.iloc[r, search_col])
                row_idx = r
                break
        else:
            pytest.fail("Task description to check not found in Excel")

        passed = _projact_page.click_task_tile(task_desc)
        update_status(row_idx, passed, self.status_col)
        if not passed:
            pytest.fail(f"click_task_tile failed for '{task_desc}'")

    def test_hover_and_click_menu(self, _projact_page):
        # attempt to click visible menu item; update a reasonable row if exists
        df, type_col, search_col = get_sheet_info()
        row_idx = find_row_by_type(df, "hover and click menu") or (len(df)-1)
        passed = True
        try:
            _projact_page.hover_and_click_menu()
        except Exception as e:
            passed = False
            print(f"[ERROR] hover_and_click_menu: {e}")
        finally:
            update_status(row_idx, passed, self.status_col)
            if not passed:
                pytest.fail("hover_and_click_menu test failed")
