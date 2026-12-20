// Popular phones, one entry each: the screen's CSS size, its corner radius, the status bar (the top safe area, down to
// the bottom of the camera cutout) and the bottom bar (the home indicator's safe area), and the camera cutout drawn in
// the status bar. `kind` picks the bezel drawn around the screen. All lengths are CSS px, which are points on iPhone and
// dp on Android. Sources are named per device; "est." marks a value that is an estimate, not a published number.
export type Kind = 'iphone' | 'android' | 'se'
export type Cutout = { type: 'island' | 'hole'; w: number; h: number; top: number }
export type Device = {
	id: string
	name: string
	group: 'iPhone' | 'Android'
	kind: Kind
	w: number
	h: number
	radius: number
	status: number
	bar: number
	cutout: Cutout | null
	// The bezel on each side of the screen; the body's outer radius is `bodyRadius`.
	bezel: { side: number; top: number; bottom: number }
	bodyRadius: number
	// The metal rim round the body and the side buttons showing past it. Drawn in CSS, not Apple's, Google's or Samsung's art;
	// widths, button positions (top and height from the body's top edge) and light-to-dark values are read from the same
	// artwork the measurements above come from: `rim.w` is the width of the metal band (the art's bright gradient, before
	// the black glass border), `rim.light`/`dark`/`edge` its sheen and its outer edge line. Illustration colours, not UI tokens.
	rim: { w: number; light: string; dark: string; edge: string }
	buttonDepth: number
	buttons: { side: 'left' | 'right'; top: number; h: number }[]
}

// In dark mode every phone's frame is the same: a near-black body and rim, a thin soft-gray edge so it still reads as a phone,
// and side buttons in that soft gray. A light or silver rim would glow on a dark page. Illustration colours, not UI tokens.
export const DARK_RIM = { light: '#2c2c2f', dark: '#121213', edge: '#4d4d52', button: '#4d4d52' }

export const DEVICES: Device[] = [
	// SE (3rd gen): 375x667 and a 20pt status bar, no bottom inset, a square screen (Apple HIG, useyourloaf.com screen sizes).
	// Body 67.3 x 138.4 mm and screen 58.4 x 103.9 mm (Apple tech specs) at 6.42 px per mm: a 432 x 889 body, a 28.5 px side
	// bezel and 111 px above and below. Body radius 60 is Apple-published only in the accessory guidelines (not public).
	{ id: 'iphone-se', name: 'iPhone SE', group: 'iPhone', kind: 'se', w: 375, h: 667, radius: 0, status: 20, bar: 0, cutout: null, bezel: { side: 28.5, top: 111, bottom: 111 }, bodyRadius: 60, rim: { w: 3, light: '#3a3a3c', dark: '#1a1a1c', edge: '#111112' }, buttonDepth: 0, buttons: [] },
	// The three 16s: screen size, safe areas (top/bottom) and screen radius from useyourloaf.com/blog/iphone-16-screen-sizes and
	// github.com/kylebshr/ScreenCorners (_displayCornerRadius); Xcode is not installed here, so these are published values.
	// Bezel, body radius and island measured from Apple's Product Bezels PNGs (developer.apple.com/design/resources, Bezel-iPhone-16,
	// "Black" front, 3x): the frame's opaque pixels at the middle row and column, the screen's transparent hole, the island's
	// opaque run in the top of the hole, and the body corner fitted as a circle (the radius whose rounded rectangle differs least in area from the frame's outline). Each / 3 gives pt.
	// 16: body 1297x2674 px = 432.3x891.3 pt around the 393x852 screen; frame 59 px = 19.67 pt on every side; body radius 76;
	// island 375x110 px = 125x36.67 pt, 34 px = 11.33 pt below the screen's top, centred.
	{ id: 'iphone-16', name: 'iPhone 16', group: 'iPhone', kind: 'iphone', w: 393, h: 852, radius: 55, status: 59, bar: 34, cutout: { type: 'island', w: 125, h: 36.67, top: 11.33 }, bezel: { side: 19.67, top: 19.67, bottom: 19.67 }, bodyRadius: 76, rim: { w: 5.33, light: '#8a8b8e', dark: '#38393b', edge: '#2e2f31' }, buttonDepth: 2.67, buttons: [ { side: 'left', top: 185.3, h: 41.3 }, { side: 'left', top: 257.7, h: 67.3 }, { side: 'left', top: 343.3, h: 67.3 }, { side: 'right', top: 280.7, h: 107 } ] },
	// 16 Pro: body 1293x2710 px = 431x903.3 pt around 402x874; frame 43 px side = 14.33 pt, 44 px top and bottom = 14.67 pt; body
	// radius 78; island 374x107 px = 124.67x35.67 pt, 43 px = 14.33 pt below the screen's top.
	{ id: 'iphone-16-pro', name: 'iPhone 16 Pro', group: 'iPhone', kind: 'iphone', w: 402, h: 874, radius: 62, status: 62, bar: 34, cutout: { type: 'island', w: 124.67, h: 35.67, top: 14.33 }, bezel: { side: 14.33, top: 14.67, bottom: 14.67 }, bodyRadius: 78, rim: { w: 5.33, light: '#8f8c85', dark: '#222222', edge: '#1f1f1f' }, buttonDepth: 2.67, buttons: [ { side: 'left', top: 185, h: 42 }, { side: 'left', top: 257.7, h: 67.7 }, { side: 'left', top: 343.3, h: 67.7 }, { side: 'right', top: 281, h: 106.7 } ] },
	// 16 Pro Max: body 1407x2956 px = 469x985.3 pt around 440x956; frame 43/44 px side = 14.33 pt, 44 px top and bottom = 14.67 pt;
	// body radius 78; island 374x108 px = 124.67x36 pt, 43 px = 14.33 pt below the screen's top.
	{ id: 'iphone-16-pro-max', name: 'iPhone 16 Pro Max', group: 'iPhone', kind: 'iphone', w: 440, h: 956, radius: 62, status: 62, bar: 34, cutout: { type: 'island', w: 124.67, h: 36, top: 14.33 }, bezel: { side: 14.33, top: 14.67, bottom: 14.67 }, bodyRadius: 78, rim: { w: 5.33, light: '#8f8c85', dark: '#222222', edge: '#1f1f1f' }, buttonDepth: 3, buttons: [ { side: 'left', top: 185.3, h: 42 }, { side: 'left', top: 258, h: 67.7 }, { side: 'left', top: 343.7, h: 67.7 }, { side: 'right', top: 281.3, h: 106.7 } ] },
	// Pixel 9: 1080x2424 px at 420 dpi = 2.625 px per dp, so every dp below is px / 2.625. Screen 412x923 holds (411.4x923.4).
	// Body, bezel, display radius and punch-hole are from Android Studio's official Pixel 9 device skin
	// (plugins/android/resources/device-art-resources/pixel_9: layout, back.webp, mask.webp): the layout's display corner_radius of
	// 87 px = 33.14 dp is not the visible screen's (the emulator masks the display with it and the skin art draws its own): the screen
	// radius is 59.9 dp, area-fitted to Google's store front render (the screen's outline is 117 px wide there, so 3.52 dp per
	// px: radius 17 px; the body's fits 23 px = 81 dp, the same as the skin's 80.76; screen 59.9 is the body less the bezel, so the
	// corners are concentric and the black border is even round them); the display sits at (55, 58) in a 1191x2531 px body (the layout's 1198 counts the power button), so the
	// bezel is 55.5 px = 21.14 dp each side, 58 px above and 49 px below. The skin's art is uneven, the phone is not: 72.0 x 152.8 mm
	// body (Google spec) around a 6.3" 1080x2424 screen of 65.1 x 146.2 mm gives 3.45 mm = 21.8 dp at the sides and 3.3 mm = 20.9 dp
	// top and bottom, and Google's store front render (store.google.com/product/pixel_9, the pair of fronts on green) shows
	// 19.9 dp at the side and 17.7 dp at the top; so the bezel is even. Re-measured on the render's pixels (row profile: rim 107-109, black 110-112, screen from 113; 116 px = 412 dp, 3.55 dp per px) it is 5.5 px = 19.5 dp of which the metal rim reads about 6 dp, the rest black; 19.5 dp is used, body 451 dp = 71.5 mm against the spec's 72.0; the body corner, fitted as a circle
	// to back.webp's outline, is 212 px = 80.76 dp; the mask's punch-hole is 80x80 px = 30.48 dp (Google's store front render agrees: the dark disk is 7.3% of the screen's width = 30 dp, 17.7 dp below its top), centred, its top 46 px = 17.52 dp
	// below the screen's top. Gesture bar 24 dp: the 63 px navigationBars inset of a running Android 15 (API 35) emulator with
	// gesture navigation. Status bar 48 dp: Android takes the status bar as tall as the cutout's bottom when that is taller than
	// the default (the emulator confirms it: its own 136 px cutout gives a 136 px bar), and the skin's hole ends 126 px = 48 dp
	// down. The emulator's own cutout and 47 px corners are generic, not the Pixel 9's, so only the skin gives those.
	// Final fit, from a sharper front render (OnLeaks x 91mobiles, pre-release Pixel 9 Pro; the 9 Pro shares the Pixel 9's 72.0 x 152.8 mm
	// body and front, so this is a near-match, not the retail Pixel 9): scale from the screen, 364 px = 412 dp (1.132 dp per px; the body then
	// reads 400 px = 453 dp). Boundary points of each outline circle-fitted at all four corners (residual under 1 px): screen corner 53.7 px = 60.8 dp,
	// black glass's outer corner 63 px = 71.3 dp. Left, top and bottom edges read an even 17.9 px = 20.3 dp from screen to body edge (the right
	// side shows the side wall, so it is not used), of which the rim band is 8.2 px = 9.3 dp and the black glass the rest; body corner = glass
	// corner + rim = 80.6 dp. Punch-hole 23 px = 26 dp across, centred, its centre 29.3 px = 33.1 dp below the screen's top, so its top is 20.4 dp.
	// These replace the values above where they differ (screen radius 60.8, bezel 20.3, rim 9.3, hole 26 at top 20.4, body radius 80.6).
	{ id: 'pixel-9', name: 'Pixel 9', group: 'Android', kind: 'android', w: 412, h: 923, radius: 60.8, status: 48, bar: 24, cutout: { type: 'hole', w: 26, h: 26, top: 20.4 }, bezel: { side: 20.3, top: 20.3, bottom: 20.3 }, bodyRadius: 80.6, rim: { w: 9.3, light: '#a0a0a3', dark: '#626265', edge: '#3c3c3e' }, buttonDepth: 2.67, buttons: [ { side: 'right', top: 262.5, h: 75 }, { side: 'right', top: 381.3, h: 138.3 } ] },
	// Galaxy S25 and S25 Ultra: ESTIMATES (Samsung's emulator skins need a Samsung login, so none was read). Built from public
	// sources, scaled so the screen is its CSS size:
	//  - S25 screen 1080x2340 px at 3x = 360x780; Ultra 1440x3120 px at 3.5x = 411.4x891.4, so 412x891 (screen sizes, GSMArena,
	//    Samsung regional spec pages; yesviz.com/devices/samsung-s25-ultra for the Ultra's 412x891).
	//  - Bodies: S25 146.9x70.5 mm, Ultra 162.8x77.6 mm (Samsung spec sheets via O2 UK and Columbia CUIT; GSMArena). Screens:
	//    S25 6.2", Ultra 6.9" full-rectangle diagonals (Samsung regional pages), which give 66.0 mm and 73.4 mm wide, so 5.455
	//    and 5.613 dp per mm.
	//  - The Ultra's front: Samsung's design page (design.samsung.com/global/contents/galaxy-s25, samsung-galaxy-s25-popup-2-1.png
	//    front view, and p-2.png zoomed corner), measured in pixels against the 77.6 mm body width (5.5 px per mm; its height
	//    then comes to 163.0 mm against the stated 162.8): frame plus black border 12 px = 2.18 mm = 12.2 dp on every side;
	//    punch-hole 18 px = 3.26 mm = 18.3 dp across, centred, 11 px = 2.0 mm = 11.2 dp below the screen's top; the body corner,
	//    an area-fitted circle on the front view's outline, is 29 px = 5.26 mm = 29.5 dp, and the screen corner is the body's
	//    less the 12.2 dp bezel, 17.3 dp (a direct fit on the front view's screen gives 16.3 dp, within its noise). Pixel noise
	//    of the render is about 1 px, so +/-0.2 mm. (p-2.png's zoomed corner is not at a known scale and was not used.)
	//  - The S25 takes the same millimetres: Samsung calls the three models "a uniform shape" (same design page), so the corner
	//    radii, border and punch-hole are the Ultra's in mm, at the S25's 5.455 dp per mm. Its spec-derived bezel (2.25 mm side,
	//    1.95 mm top) agrees with that to the precision of the rounded 6.2" diagonal.
	//  - Gesture bar 24 dp: AOSP's gesture navigation inset (a running Android 15 emulator reads 63 px at 2.625x = 24 dp); One
	//    UI's own value is not published. Status bar: the cutout's bottom (Android makes the bar at least that tall, as the
	//    Pixel 9 emulator showed), i.e. 28.7 dp and 29.5 dp; One UI's real value is not published either. Still estimates:
	//    everything on these two phones except the screen sizes and body millimetres.
	{ id: 'galaxy-s25', name: 'Galaxy S25', group: 'Android', kind: 'android', w: 360, h: 780, radius: 16.7, status: 28.7, bar: 24, cutout: { type: 'hole', w: 17.8, h: 17.8, top: 10.9 }, bezel: { side: 12, top: 12, bottom: 12 }, bodyRadius: 28.7, rim: { w: 6, light: '#e6e6ea', dark: '#a0a0a4', edge: '#85858a' }, buttonDepth: 3, buttons: [ { side: 'right', top: 163, h: 120.4 }, { side: 'right', top: 336, h: 61.2 } ] },
	{ id: 'galaxy-s25-ultra', name: 'Galaxy S25 Ultra', group: 'Android', kind: 'android', w: 412, h: 891, radius: 17.3, status: 29.5, bar: 24, cutout: { type: 'hole', w: 18.3, h: 18.3, top: 11.2 }, bezel: { side: 12.2, top: 12.2, bottom: 12.2 }, bodyRadius: 29.5, rim: { w: 6.1, light: '#e6e6ea', dark: '#a0a0a4', edge: '#85858a' }, buttonDepth: 3, buttons: [ { side: 'right', top: 168, h: 124 }, { side: 'right', top: 346, h: 63 } ] },
]

// Rim and button sources: iPhone 16 family from Apple's Product Bezels PNGs (Bezel-iPhone-16: the metal band is the bright gradient
// 16 px / 5.33 pt wide before the black glass; buttons are the opaque runs beyond the body edge, 8 px / 2.67 pt deep, 9 px on the
// Pro Max). Pixel 9 from the skin's back.webp (rim 16 px / 6.1 dp; right-side runs 689-885 and 1001-1363 px, 7 px / 2.67 dp deep).
// S25 Ultra from Samsung's design-page front view (rim 6 px of 5.5 px per mm = 6.1 dp; two right-side buttons 3 px deep: the
// first 315-437 px and the second 490-552 px of the image against a body top at 150). The S25's rim is the same millimetres;
// its buttons are the Ultra's mm positions at the S25's scale (estimate). The SE has no art here: a thin dark rim, no buttons.
export const DEFAULT_PHONE = 'iphone-16'
export const deviceOf = (id: string) => DEVICES.find((d) => d.id === id)

// The screen's corner radius with the frame off: a flat screen keeps the device's own; the SE's square one is softened.
export const flatRadius = (d: Device) => d.radius || 12
