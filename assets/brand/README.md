# Application artwork

The three WebP files are the maintainer-supplied originals, retained byte for byte.

| Asset | Purpose |
| --- | --- |
| `BEZZ-favicon.webp` | Primary application logo; README light/default image |
| `sfondo.webp` | Transparent/light artwork; README dark-theme image |
| `logo-animation.webp` | Original animated brain artwork for future graphical surfaces |
| `BEZZ.ico` | Windows shortcut icon, a format-only conversion of `BEZZ-favicon.webp` |

![Application logo](BEZZ-favicon.webp)

![Original animated artwork](logo-animation.webp)

The terminal remains text-based; the original assets are available for future IDE and other graphical frontends. `Install-Launcher.ps1` uses the ICO when creating a new Windows desktop shortcut. The existing shortcut is not silently replaced. See [artwork usage terms](LICENSE); the project's software remains MIT-licensed.
