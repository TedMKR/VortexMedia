import unittest

from vortexmedia.updates import download_url, newer_tag, RELEASES


class Releases(unittest.TestCase):
    def test_versions_and_fixed_download_hosts(self):
        self.assertEqual(newer_tag(b'{"tag_name":"v0.2.10"}', "0.2.9"), "v0.2.10")
        self.assertIsNone(newer_tag(b'{"tag_name":"v0.2.5"}', "0.2.5"))
        self.assertIsNone(newer_tag(b'{"tag_name":"v0.2.4"}', "0.2.5"))
        for data in (b'{}', b'{"tag_name":"v1.2.3","prerelease":true}', b'{"tag_name":"v1.2.3/evil"}'):
            with self.assertRaises(ValueError):
                newer_tag(data, "0.2.5")
        for os, path in [("win32", "download/v1.0.0/VortexMedia-Setup-x64.exe"),
                         ("darwin", "download/v1.0.0/VortexMedia-macOS-universal.zip"),
                         ("linux", "tag/v1.0.0")]:
            self.assertEqual(download_url("v1.0.0", os), RELEASES + "/" + path)
