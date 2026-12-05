import json
import tempfile
import unittest
from pathlib import Path

import helpers  # noqa: F401

import config


class FakeSecretStore:
    """Stands in for the system's secret store."""

    LABEL = "Fake store"

    class SecretStoreError(RuntimeError):
        pass

    def __init__(self, token=""):
        self.token = token
        self.deleted = False

    def available(self):
        return True

    def get_token(self):
        return self.token

    def set_token(self, token):
        self.token = token

    def delete_token(self):
        self.deleted = True
        self.token = ""


class ConfigFiles(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

        self.saved = (config.CONFIG_DIR, config.CONFIG_PATH, config.secret_store)

        config.CONFIG_DIR = Path(self.tmp.name)
        config.CONFIG_PATH = config.CONFIG_DIR / "config.json"
        config.secret_store = FakeSecretStore("from-the-store")

        self.addCleanup(self.restore)

    def restore(self):
        config.CONFIG_DIR, config.CONFIG_PATH, config.secret_store = self.saved

    def write(self, data):
        config.CONFIG_PATH.write_text(json.dumps(data))

    def test_a_new_setup_uses_the_secret_store(self):
        loaded = config.load()
        self.assertEqual(loaded["token_storage"], config.SECURE)
        self.assertEqual(loaded["ha_url"], "")

    def test_old_store_names_are_migrated(self):
        for old in ("kwallet", "credential_manager", "something-else"):
            self.write({"ha_url": "https://x", "token_storage": old})
            loaded = config.load()
            self.assertEqual(loaded["token_storage"], config.SECURE)
            self.assertEqual(loaded["token"], "from-the-store")

    def test_a_token_in_the_file_is_used_when_the_file_is_the_store(self):
        self.write({"token_storage": "file", "token": "plain"})
        self.assertEqual(config.load()["token"], "plain")

    def test_missing_behaviour_keys_get_defaults(self):
        self.write({"behaviour": {"unload_when_hidden": True}})
        behaviour = config.load()["behaviour"]
        self.assertTrue(behaviour["unload_when_hidden"])
        self.assertIn("browser_memory_mb", behaviour)
        self.assertEqual(behaviour["close_on_outside"], {"tray": False, "shortcut": False})

    def test_saving_to_the_secret_store_keeps_the_token_out_of_the_file(self):
        data = config.default_config()
        data["token"] = "secret"
        data["token_storage"] = config.SECURE
        config.save(data)
        self.assertEqual(config.secret_store.token, "secret")
        self.assertEqual(json.loads(config.CONFIG_PATH.read_text())["token"], "")

    def test_saving_to_the_file_removes_the_stored_copy(self):
        data = config.default_config()
        data["token"] = "secret"
        data["token_storage"] = config.FILE
        config.save(data)
        self.assertTrue(config.secret_store.deleted)
        self.assertEqual(json.loads(config.CONFIG_PATH.read_text())["token"], "secret")

    def test_redirects_are_off_by_default(self):
        self.assertFalse(config.default_config()["follow_redirects"])

    def test_the_old_shortcuts_map_becomes_bindings(self):
        self.write({"shortcuts": {"light.kitchen": {"keys": "Ctrl+Alt+K", "name": "Kitchen"}}})
        bindings = config.load()["bindings"]
        self.assertEqual(bindings[0]["entity"], "light.kitchen")
        self.assertEqual(bindings[0]["keys"], "Ctrl+Alt+K")


if __name__ == "__main__":
    unittest.main()
