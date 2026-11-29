# Sony BDP-S580 clean Home trial — M07.R.0635

This build removes the **Erase BD Data**, **Video Search**, and **Music Search** Home-menu registrations. Play Disc and Settings remain the two static categories. Settings stays available. Local music and movie playback use the exact native binaries from 0634, which the owner reports installed successfully and continues to play music and movies.

Home has larger category titles, wider spacing, and a larger selected icon relative to its neighbor. The headings move slightly upward with more separation above the disc row. This is a cleaner layout using Sony's existing XMB renderer and artwork, not the earlier mockup's replacement tile interface.

Removing the Buda and Explorer registrations eliminates those competing selections. Play Disc retains category order 0 and Settings order 1. The player's existing disc recognition and selection logic remains in use. The actual default highlight with DVD, Blu-ray, audio CD, empty tray, and USB present must be checked on the player; offline inspection cannot verify it. The category heading and the playable item beneath it remain separate controls.

The payloads for the omitted plugins remain on flash, but their Home registrations are removed. No BD data is erased. The BD playback engine and Settings provider are unchanged. Removing Buda also removes the manual Erase BD Data shortcut from Home.

## Install and check

1. Burn `BDP-S580-clean-home-0635-experimental.iso` as a disc image to a new CD-R and enable verification. [ImgBurn](https://www.imgburn.com/) is one Windows option; choose **Write image file to disc**. The disc root must contain `MSB07-FW.BIN` and `MSB07-FW.ID`.
2. Use the same CD update process that worked for 0634. The offered update is **M07.R.0635**. System Information is still expected to show **M07.R.0631**, because the compiled runtime version label is unchanged.
3. With the tray empty, check that Play Disc and Settings are readable and the unwanted entries are gone. There is no new synthetic Play item for an empty tray.
4. Insert a DVD, Blu-ray, and audio CD separately. Check the highlighted disc item, press OK, and test playback, stop, return to Home, and eject. Repeat once after a cold boot with a disc loaded. If USB media is connected, also check which local item receives focus.
5. Open Settings, navigate into and back out of a submenu, and verify that the list has no clipping. A photo of Home with a disc loaded will allow the next visual adjustment to match the actual screen.

For an earlier custom CD, the owner reports that the player prompted for the update, completed all nine steps, rebooted, and ejected the disc. That exact sequence is not yet confirmed for 0635; record what this build does during installation.

## Validation and limits

All regular filesystem contents and inode/table metadata are checked against the requested replacements. The partition length, file lengths, image layout, and known inner/outer integrity fields are preserved or recalculated. The finished ISO is extracted with both tar and 7-Zip and checked byte-for-byte. `validation.json`, `menu-check.json`, `layout-check.json`, and `delta-check.json` record the results.

0634 installation and music/movie playback are owner-confirmed. The owner has now tested 0635 on the player and reports that it works great. Exact disc formats, menu/focus checks, and controlled performance measurements were not provided. A reinstall of an older-numbered CD and recovery from an interrupted or failed flash are not established.

