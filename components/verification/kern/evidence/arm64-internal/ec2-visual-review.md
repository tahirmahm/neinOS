# Independent visual review of the sealed EC2 guest

I reviewed six native Wayfire/Frost captures from EC2 against the founder’s original boards 07–10. The immutable Complete image had SHA-256 `aca19c8e9f292f942658536cfbf57bb3c433b8c8fe70417d503623bd217eea59`. The graphics run used guest VirGL and host llvmpipe. These observations cover the six displayed compositions.

- The desktop has the supplied grayscale alpine wallpaper, a compact top bar and a centered seven-control dock. The individual dock tiles are brighter and more separate than those in board 07. The central KERN control stands out at both sizes.
- Searchlight’s field and the three action rows have a clear reading order. Its width is approximately 770 of 1440 pixels in the ordinary frame and 685 of 1280 logical pixels in the scale-two frame, about 53.5% in both. The field and rows have stronger separation from the surround than in board 08.
- Control Centre sits at the upper right, with a header, two columns and a row of quick actions. Network reads Disconnected, Bluetooth reads No adapter, Focus reads Off, and Sound reports no available output. The broad status row and bright, separated tiles visibly differ from board 09’s continuous surface with two horizontal sliders.
- Ordinary Thunar and Control Centre fit side by side in the final composition. The frames show native navigation and a selected alpine image with a real thumbnail and larger preview. The ordinary home view retains a traditional toolbar, navigation sidebar, white icon canvas and status bar. Board 10’s larger icons, quieter chrome and softer edges remain visibly different.

| Native capture | Physical pixels | SHA-256 |
| --- | --- | --- |
| native-desktop.png | 1440×900 | `40da3b2a145e5ecce0fcb4d8ff361141f9b29eb8b7f4275bf2702e576e4b989b` |
| native-searchlight.png | 1440×900 | `4cb22e762b029b22975cdfa0918078d35c6e70a4bb5ee782db72d08a527bf46a` |
| retina-searchlight.png | 2560×1600 | `5646cf6f4eebe60c2a368b41a65e0748592fcf5c729182bef02f0bb6f04f2149` |
| clean-control.png | 1440×900 | `24d0c56afee4b2089871d02ff6435f6f3b298062566766570cf04bd6b74f056b` |
| clean-files-control.png | 1440×900 | `97ca7e93d8b1a31db3e9a4d9df0121ebf676c64fa1ad5d77c69d6000547be314` |
| files-preview-final.png | 1440×900 | `2122716255b6f128f15f64963d82d2c990282be397aa05cf3fbec356325d0ce8` |

## Settings closeout

The sealed EC2 floating-window scale failure is documented in `ec2-settings/`. On an additional disposable child only, the installed System.qml SHA-256 changed from `0992c0ccc06de26d3bc9e338ca06a2d721af64c6e4945782f9dc67d1830832d9` to `d8d7376503a309ec9c28b8b137cfa6ffe24bd2849dc8fa11c15f354370615746` from source `54f3386e89a9467911ba4677127f32f2bc85f7fe`. The child reached ordinary UEFI graphical boot. At closeout the scale selector had not been activated. The transaction, Keep, Revert and restart behavior of the proposed change remain unverified. The guest acknowledged ACPI shutdown with kernel `reboot: Power down`.
