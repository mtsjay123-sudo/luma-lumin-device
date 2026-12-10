// Luma Home: the lamp. A frosted shade between a short white base and a white cap, with a warm glow low in the middle
// (prototype, "EVT").
//
// Printed sections, bottom to top:
//   base : the computer (a Jetson Orin Nano Super developer kit by default) and the speaker firing down. Air comes in
//          underneath and leaves through the port window at the back.
//   deck : the lid of the base. The glow goes round a collar on it, under the shade.
//   shade: the frosted middle, an open tube. It twists onto the deck and stands 2 mm above it.
//   cap  : the white top. One round button in the middle of it is the microphone switch; the amber light is on its
//          front shoulder; four slots over the microphones let sound in. It pushes into the top of the shade.
//   tray : holds the microphone board inside the cap, screwed to three posts that hang from the cap's top.
// plus test pieces to print first.
//
// Everything is a number you can change. Measure your own parts before you print: the defaults are from the makers'
// published sizes. Print `part = "fit"` and `part = "rim"` first (under an hour together).
//
//   openscad -o base.stl -D 'part="base"' luma_case.scad      (and "deck", "shade", "cap", "tray", "fit", "rim")
//
// Base, deck, cap and tray: white PETG. Shade: natural (clear) PETG, which prints frosted. 0.2 mm layers, no supports:
// the base, the deck and the tray stand as drawn, the cap prints standing on its flat top, the shade on either end.
// Units are millimetres. License: MIT.

part = "assembly";   // base | deck | shade | cap | tray | fit | rim | assembly | exploded | cut

/* [The body] */
body_d = 168;        // across
body_h = 260;        // top to bottom (1.55 times as tall as wide, as in the picture)
wall = 2.4;          // base and deck
shade_wall = 1.6;    // the shade: thin enough to glow, thick enough to hold
edge_r = 20;         // the rounding under the base
shoulder_r = 42;     // the rounding at the top of the cap
start_a = 40;        // how steeply a rounding starts, from flat (40 prints cleanly with no supports)
base_h = 54;         // the base section
deck_h = 7;          // the deck above it; base and deck together are the white band
seam = 2;            // the line of air between deck and shade, where the glow shows
lip = 3;             // how far the deck steps into the base
gap = 0.25;          // slack between sections

/* [The computer] */
// Jetson Orin Nano Super developer kit: the board is 100 x 79; with connectors and the fan it fills about 103 x 90.5 x 35.
board_w = 103;
board_d = 90.5;
board_h = 35;
board_lift = 4;      // the board sits on its own feet; this is room under it for air
board_y = 11.75;     // how far back of centre the board sits (back is +y)
port_w = 98;         // window in the back wall for power, network, display and USB
port_up = 2;         // bottom of the window above the board's underside
// A Raspberry Pi 5 instead (the smaller device): set pi5 = true for four M2.5 posts on its 58 x 49 hole pattern.
pi5 = false;

/* [The speaker] */
// A small speaker that comes sealed in its own box (70 x 30 x 17, 4 ohm, 3 W). It lies face down over slots in the floor.
spk_w = 71.5;
spk_d = 32;
spk_h = 17;
spk_lift = 3;        // how far above the floor it rests
spk_y = -52.5;       // its middle, in front of the board

/* [The cap: microphones, button and light] */
// The white cap stands on the shade and carries what you touch and what hears: one round button in the middle of its
// top, the amber light on its front shoulder, and the microphone board held on a tray inside, under four slots.
cap_h = 44;          // its height, the shoulder's rounding included
spigot = 8;          // the ring under the cap that pushes into the shade
mic_d = 70;          // ReSpeaker Mic Array v2.0: a round board, 70 across
mic_down = 34;       // from the cap's top to the board's face: room for the button above it
pillar_r = 44;       // three posts hang from the cap's top; the tray screws to them
slot_r = 31;         // the four slots over the microphones: how far out
slot_w = 2;
slot_len = 50;       // degrees, each
glow_d = 74;         // the collar on the deck the glow's strip goes round

/* [The button and its light] */
// A latching push button (press on, press off), two poles (2NO2NC), 16 mm across. It is the microphone switch.
btn_d = 16.2;        // its hole
btn_deep = 28;       // how far it reaches in behind the cap's top, terminals included
led_d = 3.1;         // a 3 mm LED pressed in from inside
led_at = 180;        // round from the back: the front, where it can be seen
led_tilt = 45;       // on the shoulder, half way between facing up and facing the room

/* [How the shade holds on] */
lugs = 3;            // bumps inside the shade's foot that twist under three towers on the deck
lug_w = 7;           // degrees
lug_in = 2;          // how far a bump stands in from the shade's wall
tower_h = 14;
tower_at = 60;       // where the first tower is, in degrees round from the back

$fn = 96;
R = body_d / 2;
shade_h = body_h - base_h - deck_h - seam - cap_h;
floor_t = wall;
boss = 9;            // posts for the M3 screws that hold the deck down
ins = 4.0;           // hole for an M3 heat-set insert
post_at = [90, 135, 225, 270];   // where the posts are, in degrees round from the back
post_r = R - wall - boss / 2 + 0.6;

function arc(R, Rs, zc, n = 24) = [for (i = [0 : n]) let (t = -(90 - start_a) * (1 - i / n)) [R - Rs + Rs * cos(t), zc + Rs * sin(t)]];
function flat_r(R, Rs) = R - Rs * (1 - cos(90 - start_a));   // how wide the flat is before a rounding starts

module half(R, h, Rs) {          // half the outline of a cup: flat underneath, a rounded edge, straight sides
    polygon(concat([[0, 0], [flat_r(R, Rs), 0]], arc(R, Rs, Rs * sin(90 - start_a)), [[R, h], [0, h]]));
}

module cup2d(R, h, Rs, t) {      // the same outline, hollowed to a wall t thick and open at the top
    difference() {
        half(R, h, Rs);
        intersection() {
            offset(delta = -t) union() { half(R, h + 10, Rs); mirror([1, 0]) half(R, h + 10, Rs); }
            translate([0, -1]) square([R, h + 12]);
        }
    }
}

module cup(R, h, Rs, t) { rotate_extrude($fn = 180) cup2d(R, h, Rs, t); }
module solid(R, h, Rs) { rotate_extrude($fn = 180) half(R, h, Rs); }

module at(a) { rotate([0, 0, 90 - a]) children(); }             // a degrees round from the back (+y), towards +x
module ring_piece(r1, r2, a, w, h) { at(a + w / 2) rotate_extrude(angle = w, $fn = 180) translate([r1, 0]) square([r2 - r1, h]); }

module slots(n, len, w, pitch) { // a row of slots, centred
    for (i = [0 : n - 1]) translate([(i - (n - 1) / 2) * pitch, 0, 0]) hull() {
        translate([0, -len / 2 + w / 2, 0]) cylinder(d = w, h = 20, center = true, $fn = 24);
        translate([0, len / 2 - w / 2, 0]) cylinder(d = w, h = 20, center = true, $fn = 24);
    }
}

// ---- base: the computer and the speaker --------------------------------------------------------------------------------
module base() {
    post_top = base_h - lip - 0.3;
    difference() {
        union() {
            cup(R, base_h, edge_r, wall);
            intersection() {       // everything inside is trimmed to the cup's own outline
                solid(R, base_h, edge_r);
                union() {
                    for (a = post_at) at(a) translate([post_r, 0, 0]) cylinder(d = boss, h = post_top);
                    if (pi5) {      // four M2.5 posts on the Pi 5's hole pattern (58 x 49)
                        translate([0, board_y, floor_t]) for (x = [-29, 29], y = [-24.5, 24.5]) translate([x, y, 0])
                            difference() { cylinder(d = 6, h = board_lift + 3); cylinder(d = 2.2, h = board_lift + 4); }
                    } else {        // four guides: the kit stands on its own feet between them
                        translate([0, board_y, floor_t]) for (x = [-1, 1], y = [-1, 1])
                            translate([x * (board_w / 2 + 1.5), y * (board_d / 2 - 10), 4.5]) cube([2, 14, 9], center = true);
                    }
                    // the speaker's cradle: two rests it lies on and a low wall at each end
                    for (x = [-1, 1]) translate([x * (spk_w / 2 - 3), spk_y, floor_t + spk_lift / 2]) cube([6, spk_d, spk_lift], center = true);
                    for (x = [-1, 1]) translate([x * (spk_w / 2 + 1.2), spk_y, floor_t + (spk_lift + 7) / 2]) cube([1.6, spk_d - 8, spk_lift + 7], center = true);
                }
            }
        }
        for (a = post_at) at(a) translate([post_r, 0, post_top - 10]) cylinder(d = ins, h = 11);   // heat-set inserts
        // air in from below, under the board
        translate([0, board_y, 0]) slots(9, 60, 4, 9);
        // the speaker's sound out, under the base (it stands on feet)
        translate([0, spk_y, 0]) slots(7, 22, 3, 8.5);
        // the back: one window for every port on the board's rear edge, open to the rim so nothing bridges
        translate([-port_w / 2, board_y + board_d / 2 - 1, floor_t + board_lift + port_up]) cube([port_w, R, base_h]);
        // four recesses for stick-on rubber feet
        for (a = [45, 135, 225, 315]) at(a) translate([R - 26, 0, -0.01]) cylinder(d = 13, h = 0.8);
    }
}

// ---- deck: the lid of the base; the glow stands on it --------------------------------------------------------------------
// Solid, so the base is closed: the speaker and the fan are in a different room from the microphones.
tower_out = R - shade_wall - 0.35;
tower_in = tower_out - 5.2;
lug_low = 4.5;       // a bump's underside, above the shade's rim
lug_tall = 3;        // its straight part; a 45 degree ramp above it makes it printable
slot_low = seam + lug_low - 0.5;
slot_high = seam + lug_low + lug_tall + lug_in + 0.4;
collar_h = 8;

module deck() {
    bevel = wall + gap;
    difference() {
        union() {
            translate([0, 0, -lip]) cylinder(r = R - wall - gap, h = lip + 0.01, $fn = 180);        // the step down into the base
            cylinder(r1 = R - wall - gap, r2 = R, h = bevel, $fn = 180);                            // out to full width at 45 degrees
            translate([0, 0, bevel]) cylinder(r = R, h = deck_h - bevel, $fn = 180);
            translate([0, 0, deck_h]) {
                // the collar the glow's strip goes round, facing out
                difference() {
                    cylinder(d = glow_d, h = collar_h);
                    translate([0, 0, -1]) cylinder(d = glow_d - 4.8, h = collar_h + 2);
                }
                // three towers the shade twists onto, and three small rests that hold its rim up off the deck
                for (i = [0 : lugs - 1]) {
                    difference() {
                        ring_piece(tower_in, tower_out, tower_at + i * 360 / lugs, 40, tower_h);
                        ring_piece(tower_out - lug_in - 0.9, tower_out + 1, tower_at + i * 360 / lugs - 12, lug_w + 5, tower_h + 1);                      // the way in, from above
                        translate([0, 0, slot_low]) ring_piece(tower_out - lug_in - 0.9, tower_out + 1, tower_at + i * 360 / lugs, 30, slot_high - slot_low);   // then round, under the roof
                    }
                    ring_piece(R - shade_wall - 1.4, R - 0.4, i * 360 / lugs, 8, seam);
                }
            }
        }
        // four M3 screws down into the base's posts; their heads are under the shade
        for (a = post_at) at(a) translate([post_r, 0, -lip - 1]) { cylinder(d = 3.4, h = lip + deck_h + 2, $fn = 24); translate([0, 0, lip + deck_h + 1 - 3.5]) cylinder(d = 6.4, h = 4, $fn = 24); }
        // the cables' way up, at the back: the microphones' USB cable, the button's three wires to the computer, the glow's two
        translate([0, glow_d / 2 + 2, 0]) cube([17, 10, 40], center = true);
        // room for the posts' tops
        for (a = post_at) at(a) translate([post_r, 0, -lip - 1]) cylinder(d = boss + 1.2, h = 1.31);
    }
}

// ---- shade: the frosted middle ----------------------------------------------------------------------------------------------
// An open tube, drawn standing on its top edge; the bumps are near its foot, which prints last.
module lug(a) {
    hull() {
        ring_piece(R - shade_wall - lug_in, R - shade_wall + 0.2, a, lug_w, lug_tall);
        translate([0, 0, -lug_in]) ring_piece(R - shade_wall - 0.05, R - shade_wall + 0.2, a, lug_w, 0.1);
    }
}

module shade() {
    difference() { cylinder(r = R, h = shade_h, $fn = 180); translate([0, 0, -1]) cylinder(r = R - shade_wall, h = shade_h + 2, $fn = 180); }
    for (i = [0 : lugs - 1]) translate([0, 0, shade_h - lug_low - lug_tall]) lug(tower_at + i * 360 / lugs - 12);
}

module rim() {   // the last 16 mm of the shade's foot, to try the twist on the deck before printing the whole shade
    intersection() { shade(); translate([0, 0, shade_h - 16]) cylinder(r = R + 1, h = 17); }
}

// ---- cap: the button, the light and the microphones ---------------------------------------------------------------------
// Drawn the way it prints: standing on its flat top. z is measured down from the top.
cap_in = R - shade_wall - gap;           // the ring under it pushes into the shade this snugly
led_r = R - shoulder_r + shoulder_r * cos(led_tilt);   // where the light comes through the shoulder
led_z = shoulder_r * sin(90 - start_a) - shoulder_r * sin(led_tilt);
tray_z = mic_down + 1.6;                 // the board's back rests on the tray here
pillar_at = [30, 150, 270];

module cap() {
    difference() {
        union() {
            cup(R, cap_h, shoulder_r, wall);
            // the ring under the cap, with six small ribs that make it a snug push into the shade
            translate([0, 0, cap_h - 0.01]) difference() {
                union() {
                    cylinder(r = cap_in, h = spigot, $fn = 180);
                    for (i = [0 : 5]) at(i * 60) translate([cap_in - 0.2, -1, 0]) cube([0.55, 2, spigot - 1.5]);
                }
                translate([0, 0, -1]) cylinder(r = cap_in - 2, h = spigot + 2, $fn = 180);
            }
            intersection() {
                solid(R, cap_h, shoulder_r);
                union() {
                    // three posts that hang from the top; the tray screws to their ends
                    for (a = pillar_at) at(a) translate([pillar_r, 0, 0]) cylinder(d = 8, h = tray_z);
                    // a thicker boss behind the button, so its nut pulls against something flat
                    cylinder(d = btn_d + 9, h = wall + 1.2);
                    // and behind the light, to hold it straight
                    at(led_at) translate([led_r, 0, led_z]) rotate([0, -(90 - led_tilt), 0]) translate([0, 0, -1]) cylinder(d = 7, h = 7);
                }
            }
        }
        // the button: one round hole in the middle of the top
        translate([0, 0, -1]) cylinder(d = btn_d, h = wall + 4, $fn = 48);
        // its light, hard-wired to the microphones' power: lit means they can hear
        at(led_at) translate([led_r, 0, led_z]) rotate([0, -(90 - led_tilt), 0]) translate([0, 0, -10]) cylinder(d = led_d, h = 14, $fn = 24);
        // four slots over the microphones
        for (i = [0 : 3]) at(45 + i * 90 + slot_len / 2) translate([0, 0, -1]) rotate_extrude(angle = slot_len, $fn = 120)
            translate([slot_r - slot_w / 2, 0]) square([slot_w, wall + 2]);
        // M3 heat-set inserts in the posts' ends
        for (a = pillar_at) at(a) translate([pillar_r, 0, tray_z - 7]) cylinder(d = ins, h = 8);
    }
}

// ---- tray: holds the microphone board under the cap's top ----------------------------------------------------------------
// Drawn as it prints: flat on the bed, the board's ledge up. In the lamp it hangs from the cap's three posts.
module tray() {
    difference() {
        union() {
            cylinder(d = mic_d + 5, h = 2 + 2.2);                                     // the ledge and a low rim that centres the board
            for (a = pillar_at) hull() { cylinder(d = 10, h = 2); at(a) translate([pillar_r, 0, 0]) cylinder(d = 9, h = 2); }
        }
        translate([0, 0, -1]) cylinder(d = mic_d - 8, h = 10);                    // open under the board
        translate([0, 0, 2]) cylinder(d = mic_d + 0.8, h = 5);                    // where the board lies
        at(0) translate([mic_d / 2, 0, 2 + 2.2]) cube([22, 30, 6], center = true);   // its USB plug, at the back
        for (a = pillar_at) at(a) translate([pillar_r, 0, -1]) cylinder(d = 3.4, h = 6, $fn = 24);
    }
}

// ---- small parts -----------------------------------------------------------------------------------------------------------
module fit() {    // print this first: thin frames to try your computer, your speaker and your microphone board in, and a plate
                  // as thick as the cap's top with the button's hole and the light's, to try them
    difference() { cube([board_w + 6, board_d + 6, 2], center = true); cube([board_w + 1, board_d + 1, 4], center = true); }
    translate([0, (board_d + 6) / 2 + (spk_d + 5) / 2 + 4, 0]) difference() { cube([spk_w + 5, spk_d + 5, 2], center = true); cube([spk_w, spk_d, 4], center = true); }
    translate([0, -(board_d + 6) / 2 - (mic_d + 5) / 2 - 4, 0])
        difference() { cylinder(d = mic_d + 5, h = 2, center = true); cylinder(d = mic_d + 0.8, h = 4, center = true); }
    translate([board_w / 2 + 22, 0, -1]) difference() {
        cube([30, 44, wall]);
        translate([15, 14, -1]) cylinder(d = btn_d, h = wall + 2, $fn = 48);
        translate([15, 34, -1]) cylinder(d = led_d, h = wall + 2, $fn = 24);
    }
}

// ---- what to draw ----------------------------------------------------------------------------------------------------------
white = [0.96, 0.96, 0.94];

module insides() {  // the bought parts, to see how they sit
    color([0.25, 0.6, 0.3, 0.7]) translate([0, board_y, floor_t + board_lift + board_h / 2]) cube([board_w, board_d, board_h], center = true);
    color([0.15, 0.15, 0.16]) translate([0, spk_y, floor_t + spk_lift + spk_h / 2]) cube([spk_w - 1.5, spk_d - 1, spk_h], center = true);
}

module whole(spread = 0) {
    top = body_h + spread * 4;
    color(white) base();
    insides();
    translate([0, 0, base_h + spread]) color(white) deck();
    translate([0, 0, base_h + deck_h + spread * 1.5]) color([1, 0.72, 0.35]) difference() { cylinder(d = glow_d + 1.6, h = collar_h - 1); translate([0, 0, -1]) cylinder(d = glow_d, h = collar_h + 1); }   // the glow
    translate([0, 0, base_h + deck_h + seam + shade_h + spread * 2]) mirror([0, 0, 1]) color([1, 1, 1, 0.42]) shade();
    translate([0, 0, top - tray_z - 2 - spread * 0.6]) color(white) tray();
    translate([0, 0, top - mic_down - 1.6 - spread * 0.6]) color([0.1, 0.42, 0.36]) cylinder(d = mic_d, h = 1.6);   // the microphone board
    translate([0, 0, top - wall - btn_deep]) color([0.3, 0.3, 0.32]) cylinder(d = btn_d - 2, h = btn_deep);          // the button's body
    translate([0, 0, top]) color([0.9, 0.9, 0.88]) cylinder(d = btn_d + 2, h = 1.5);                                   // its face
    translate([0, 0, top]) mirror([0, 0, 1]) color(white) cap();
}

if (part == "base") base();
else if (part == "deck") deck();
else if (part == "shade") shade();
else if (part == "cap") cap();
else if (part == "tray") tray();
else if (part == "rim") translate([0, 0, -(shade_h - 16)]) rim();
else if (part == "fit") fit();
else if (part == "exploded") whole(46);
else if (part == "cut") difference() { whole(0); translate([0, -200, -10]) cube([300, 400, 400]); }
else whole(0);
