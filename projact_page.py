from playwright.sync_api import Page
import os
import re


class ProjactPage:
    """Page Object Model for Projact web application."""

    def __init__(self, page: Page):
        self.page = page
        # locators (strings)
        self.loc_filter_icon = 'xpath=//app-filter//a[2]/i'
        self.loc_unapproved_checkbox = 'id=chkIsUnApprovedVersion'
        self.loc_clear_team_filter = 'xpath=//app-filter//div[4]/div/div[1]/ng-select/div/span[1]'
        self.loc_project_input = 'xpath=//app-filter//div[3]/ng-select//input'
        self.loc_project_dropdown = 'xpath=//app-filter//div[3]/ng-select/ng-dropdown-panel/div'
        self.loc_search_button = 'id=btnSearch'
        self.loc_task_spans = 'xpath=//*[@id="main"]/div[3]/gtm-column/div/div/span'
        self.loc_task_tiles = "xpath=//*[@id='main']//gtm-column//ul/li"
        self.loc_menu_hover = 'xpath=//app-admin-left-side//li[3]/a[@title="Task Entry List"]'

        # form element locators as locator objects
        self.btn_add_feature = page.locator('button[title="Add Feature"]')
        self.sel_task_type = page.locator('#cboTttasktypeid')
        self.txt_description = page.locator('#txtDescription')
        self.txt_qa_hrs = page.locator('[name="QAHrs"]')
        self.txt_total_hrs = page.locator('[name="HrsRequired"]')
        self.txt_task_hrs = page.locator('#txtTSHrsrequired')
        self.btn_save_task = page.locator('#btnSaveTaskMaster')

    # helper
    def _safe_click(self, selector: str, timeout: int = 5000):
        self.page.wait_for_selector(selector, timeout=timeout)
        self.page.locator(selector).click()

    def _wait(self, ms: int):
        self.page.wait_for_timeout(ms)

    # login / title
    def login(self, username: str, password: str):
        self.page.goto("https://projact.azurewebsites.net/ProjAct/home")
        self.page.wait_for_url("https://login.microsoftonline.com/**", timeout=10000)
        self.page.fill('input[type="email"]', username)
        self.page.click('input[type="submit"]')
        self._wait(1000)
        self.page.fill('input[type="password"]', password)
        self.page.click('input[type="submit"]')
        try:
            self.page.click('#idBtn_Back')
        except Exception:
            pass
        self.page.wait_for_url("https://projact.azurewebsites.net/**", timeout=15000)

    def is_title_correct(self) -> bool:
        return "Projact" in self.page.title()

    # filters and search
    def select_unapproved_checkbox(self):
        self._wait(2000)
        try:
            self.page.reload()
        except Exception:
            pass
        self._wait(3000)
        self._safe_click(self.loc_filter_icon, timeout=10000)
        self._wait(500)
        self._safe_click(self.loc_unapproved_checkbox, timeout=5000)
        self._wait(500)
        self._safe_click(self.loc_clear_team_filter, timeout=5000)

    def filter_and_search(self, search_text: str, project_text: str):
        self.page.wait_for_selector(self.loc_project_input, timeout=10000)
        project_input = self.page.locator(self.loc_project_input)
        project_input.click()
        self._wait(500)
        project_input.fill(search_text)
        self._wait(2000)
        dropdown = self.page.locator(self.loc_project_dropdown)
        try:
            dropdown.filter(has_text=project_text).click()
        except Exception:
            # fallback: try first match
            try:
                dropdown.locator(f"text={project_text}").click()
            except Exception as e:
                print(f"[WARN] filter_and_search: could not select project '{project_text}': {e}")
        self._wait(500)
        self._safe_click(self.loc_search_button)
        self._wait(2000)

    # screenshot: prefer element capture and disable animations temporarily
    def take_screenshot(self, path: str = r"D:\Automation Script\PlayWright Test\full_page.png"):
        self._wait(500)
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
        except Exception:
            pass

        style_handle = None
        try:
            # inject CSS to freeze animations/transitions
            style_handle = self.page.add_style_tag(content="""
                * { transition: none !important; animation: none !important; }
                html, body { -webkit-transform: none !important; transform: none !important; }
            """)
        except Exception as e:
            print(f"[WARN] Could not inject style tag: {e}")

        try:
            board = self.page.locator("xpath=//*[@id='main']//gtm-board | xpath=//*[@id='main']//gtm-column")
            try:
                board.wait_for(state="visible", timeout=3000)
            except Exception:
                pass

            if board.count() and board.is_visible():
                # prefer element screenshot to avoid layout shifts
                board.screenshot(path=path)
                print(f"[INFO] Board element screenshot saved to: {path}")
            else:
                # viewport-only fallback (no full_page)
                self.page.screenshot(path=path, full_page=False)
                print(f"[INFO] Viewport screenshot saved to: {path}")

        except Exception as e:
            print(f"[ERROR] Failed to take screenshot (viewport/element): {e}")
            try:
                # last-resort: full page
                self.page.screenshot(path=path, full_page=True)
                print(f"[INFO] Full page screenshot saved to: {path}")
            except Exception as e2:
                print(f"[ERROR] Full page screenshot also failed: {e2}")
        finally:
            if style_handle:
                try:
                    style_handle.evaluate("node => node.remove()")
                except Exception:
                    pass

    # get span text; returns full text or numeric part after 'Inprogress -'
    def get_span_text(self, label: str = "Inprogress", retries: int = 3, delay: int = 2000) -> str:
        for attempt in range(1, retries + 1):
            try:
                self.page.wait_for_selector(self.loc_task_spans, timeout=8000)
                element = self.page.locator(self.loc_task_spans)
                text = element.inner_text().strip()
                # try to extract number after "Inprogress -"
                m = re.search(r'Inprogress\s*-\s*(\d+)', text, re.IGNORECASE)
                if m:
                    return m.group(1)
                return text
            except Exception as e:
                print(f"[WARN] get_span_text attempt {attempt}: {e}")
                self._wait(delay)
        return ""

    # feature creation (keeps previous behavior); alias for backward compatibility
    def add_new_feature(self, task_type: str, description: str, qa_hrs, total_hrs, task_hrs_req) -> bool:
        self.btn_add_feature.wait_for(state="visible", timeout=5000)
        self.btn_add_feature.click()
        self._wait(500)
        self.sel_task_type.click()
        self._wait(500)
        option = self.page.get_by_role("option", name=task_type)
        option.wait_for(state="visible", timeout=5000)
        option.click()
        self._wait(500)
        self.txt_description.fill(str(description))
        self._wait(300)
        self.txt_qa_hrs.fill(str(qa_hrs))
        self._wait(300)
        self.txt_qa_hrs.press("Enter")
        self.txt_total_hrs.fill(str(total_hrs))
        self._wait(300)
        ui_total = self.txt_total_hrs.input_value().strip()
        try:
            if float(ui_total) != float(total_hrs):
                print(f"[ERROR] Total Hrs mismatch: UI={ui_total}, Excel={total_hrs}")
                return False
        except Exception:
            print(f"[ERROR] Invalid total_hrs value: {total_hrs}")
            return False
        self._wait(300)
        self.txt_task_hrs.fill(str(task_hrs_req))
        if self.btn_save_task.is_enabled():
            self.btn_save_task.click()
            return True
        return False

    Add_New_Feature = add_new_feature  # backward compatibility

    # task tiles
    def get_tile_texts(self) -> list:
        self._wait(1000)
        try:
            tiles = self.page.locator(self.loc_task_tiles)
            count = tiles.count()
            return [tiles.nth(i).inner_text().strip().replace("\n", " ") for i in range(count)]
        except Exception as e:
            print(f"[ERROR] get_tile_texts: {e}")
            return []

    def _get_column_locator(self, column_name: str) -> str:
        return f"xpath=//*[@id='main']//gtm-column[.//span[contains(text(), \"{column_name}\")]]//ul/li"

    def click_task_tile(self, task_desc: str, column_name: str = "Backlog", retries: int = 3, delay: int = 2000) -> bool:
        locator = self._get_column_locator(column_name)
        for attempt in range(1, retries + 1):
            try:
                self.page.wait_for_selector(locator, timeout=5000)
            except Exception:
                self._wait(delay)
            tiles = self.page.locator(locator)
            count = tiles.count()
            for i in range(count):
                raw_text = tiles.nth(i).inner_text().strip()
                normalized_text = " ".join(raw_text.split()).lower()
                normalized_desc = " ".join(task_desc.split()).lower()
                if normalized_desc in normalized_text:
                    tile = tiles.nth(i)
                    try:
                        tile.scroll_into_view_if_needed()
                        tile.wait_for(state="visible", timeout=3000)
                        tile.click()
                        return True
                    except Exception as e:
                        print(f"[WARN] click failed for tile {i}: {e}")
            self._wait(delay)
        return False

    # menu interaction
    def hover_and_click_menu(self):
        self._wait(500)
        try:
            menu = self.page.locator(self.loc_menu_hover)
            menu.wait_for(state="visible", timeout=10000)
            menu.scroll_into_view_if_needed()
            menu.hover()
            self._wait(1000)
            try:
                menu.click()
                self._wait(5000)
                return
            except Exception:
                # if locator selects multiple anchors, click the first visible
                items = self.page.locator(self.loc_menu_hover)
                count = items.count()
                for i in range(count):
                    item = items.nth(i)
                    if item.is_visible():
                        item.scroll_into_view_if_needed()
                        item.click()
                        self._wait(5000)
                        return
                # last resort: force-click first
                if count:
                    items.first.click(force=True)
        except Exception as e:
            print(f"[ERROR] hover_and_click_menu failed: {e}")
            raise
