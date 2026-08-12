from __future__ import annotations

import threading
import unittest
from unittest import mock

from app import qq_control


def window(process: str = "QQ.exe", title: str = "QQ") -> dict:
    return {
        "hwnd": 101,
        "pid": 202,
        "process": process,
        "class": "Chrome_WidgetWin_1",
        "title": title,
        "rect": (0, 0, 1277, 862),
        "visible": True,
    }


class QQWindowDetectionTests(unittest.TestCase):
    def test_find_qq_windows_matches_process_names_case_insensitively(self):
        with mock.patch.object(qq_control, "enum_windows", return_value=[window()]):
            found = qq_control.find_qq_windows()

        self.assertEqual(1, len(found))
        self.assertEqual("QQ.exe", found[0]["process"])

    def test_browser_with_electron_window_class_is_not_qq(self):
        browser = window(process="chrome.exe", title="Another Me")

        self.assertFalse(qq_control.is_qq_window(browser))


class QQControllerTests(unittest.TestCase):
    def test_start_returns_and_locks_foreground_qq_without_deadlock(self):
        controller = qq_control.QQController()
        results = []

        with (
            mock.patch.object(qq_control, "foreground_window", return_value=window()),
            mock.patch.object(controller, "_start_monitor"),
        ):
            worker = threading.Thread(
                target=lambda: results.append(controller.start(wait_seconds=0)),
                daemon=True,
            )
            worker.start()
            worker.join(0.5)

        self.assertFalse(worker.is_alive(), "start() must not deadlock while logging")
        self.assertEqual(1, len(results))
        self.assertTrue(results[0]["ok"])
        self.assertTrue(controller.enabled)
        self.assertEqual(101, controller.locked["hwnd"])

    def test_start_waits_for_user_to_switch_from_browser_to_qq(self):
        controller = qq_control.QQController()
        foregrounds = [
            window(process="chrome.exe", title="Another Me"),
            window(),
        ]

        with (
            mock.patch.object(qq_control, "foreground_window", side_effect=foregrounds),
            mock.patch.object(qq_control.time, "sleep"),
            mock.patch.object(controller, "_start_monitor"),
        ):
            result = controller.start(wait_seconds=1)

        self.assertTrue(result["ok"])
        self.assertEqual(101, controller.locked["hwnd"])

    def test_start_times_out_without_locking_the_browser(self):
        controller = qq_control.QQController()
        browser = window(process="chrome.exe", title="Another Me")

        with (
            mock.patch.object(qq_control, "foreground_window", return_value=browser),
            mock.patch.object(qq_control.time, "sleep"),
            mock.patch.object(qq_control.time, "monotonic", side_effect=[0.0, 2.0]),
        ):
            result = controller.start(wait_seconds=1)

        self.assertFalse(result["ok"])
        self.assertFalse(controller.enabled)
        self.assertIsNone(controller.locked)

    def test_stop_returns_without_deadlock(self):
        controller = qq_control.QQController()
        controller.enabled = True
        results = []

        worker = threading.Thread(
            target=lambda: results.append(controller.stop()),
            daemon=True,
        )
        worker.start()
        worker.join(0.5)

        self.assertFalse(worker.is_alive(), "stop() must not deadlock while logging")
        self.assertEqual([{"ok": True, "message": "已关闭"}], results)

    def test_uia_send_presses_enter_after_setting_the_value(self):
        controller = qq_control.QQController()
        controller.enabled = True
        controller.locked = {
            **window(),
            "class": "TXGuiFoundation",
            "title_generic": False,
        }
        keys = []

        with (
            mock.patch.object(qq_control.user32, "IsWindow", return_value=True),
            mock.patch.object(qq_control, "_window_title", return_value="QQ"),
            mock.patch.object(qq_control, "activate_window", return_value=True),
            mock.patch.object(qq_control, "uia_find_input", return_value=object()),
            mock.patch.object(qq_control, "uia_set_value", return_value=True),
            mock.patch.object(qq_control, "send_key", side_effect=lambda vk, up=False: keys.append((vk, up))),
        ):
            result = controller.send("hello")

        self.assertTrue(result["ok"])
        self.assertEqual(
            [(qq_control._VK_RETURN, False), (qq_control._VK_RETURN, True)],
            keys,
        )

    def test_send_does_not_read_or_block_on_chat_title_changes(self):
        controller = qq_control.QQController()
        controller.enabled = True
        controller.locked = {
            **window(title="原聊天"),
            "class": "TXGuiFoundation",
            "title_generic": False,
        }

        with (
            mock.patch.object(qq_control.user32, "IsWindow", return_value=True),
            mock.patch.object(qq_control, "_window_title") as title_reader,
            mock.patch.object(qq_control, "activate_window", return_value=True),
            mock.patch.object(qq_control, "uia_find_input", return_value=object()),
            mock.patch.object(qq_control, "uia_set_value", return_value=True),
            mock.patch.object(qq_control, "send_key"),
        ):
            result = controller.send("hello")

        self.assertTrue(result["ok"])
        title_reader.assert_not_called()

    def test_send_is_blocked_while_relocking(self):
        controller = qq_control.QQController()
        controller.enabled = True
        controller.arming = True
        controller.locked = {**window(), "title_generic": True}

        result = controller.send("must not send")

        self.assertFalse(result["ok"])
        self.assertIn("锁定", result["message"])


if __name__ == "__main__":
    unittest.main()
