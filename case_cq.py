"""
BLU Bold N4 Otterbox-style case -> STEP + STL files.
Three parts: (1) PETG back shell with integrated print-in-place landscape kickstand,
(2) PETG front frame, (3) TPU outer sleeve.  Plus a small hinge test coupon.

Setup (once):   pip install cadquery
Run:            python3 blu_bold_n4_case_cadquery.py            (writes files to ./out)
All units mm.  X = width (+X = right side seen from the front, phone upright),
Y = length (+Y = top end), Z = thickness (outside of the back = 0, phone sits at z = FLOOR).

Change log vs. the original script
  * FLOOR is now 3.0 (was 1.6).  Every absolute Z that is tied to the phone is written as
    FLOOR + offset, with the offsets taken from the original design, so the phone and
    everything around it moves up 1.4 mm and all fit gaps stay the same.
  * New: kickstand flap cut from the back-shell floor (hinge, 55 deg V-stop, detent, nail scoop).
  * New: two TPU feet on the +X long edge of the sleeve.
  * New: STL export, hinge test coupon.

Revision 2 - easier adjusting (geometry code is unchanged; only parameters and the checks around them)
  * Camera window: CAM_W / CAM_H (full size), CAM_X (centre, 0 = centred), CAM_TOP (gap from the phone's top end),
    CAM_R.  The TPU camera guard now follows the window automatically (GUARD_FOLLOWS_CAM).
  * Kickstand door: KS_YC (centre along Y), KS_LEN, KS_X (hinge position across the phone), KS_W (width),
    KS_GAP (gap round the 3 free sides).  Detent ledges and the finger pull are positioned relative to the door
    (DETENT_DY, SCOOP_DY), so moving the door moves them with it.
  * End openings are named per feature (USB_*, SPK_*, SIM_*, MIC3_*, MIC_*): X = centre, W = width, H = height.
    The small top mic hole is MIC_X / MIC_W / MIC_H.
  * TPU button cover numbers (MEMBRANE, BUMP, NUB_GAP) and the front screen window (LIP_INSET, LIP_R) are parameters.
  * check_params() also checks the camera window against the case walls, the TPU guard and the door.
  * Default values reproduce revision 1, except that the guard is now centred exactly on the window
    (cy 48.35 instead of 48.5).  Set GUARD_FOLLOWS_CAM = False to get the old guard numbers back.
"""
import math
import os
import cadquery as cq

# ============================================================== PARAMETERS
# Every value below is in mm unless noted.  Each comment says WHAT it changes and in WHICH part:
#   [shell] = 1 back shell (PETG)   [frame] = 2 front frame (PETG)   [sleeve] = 3 TPU sleeve
#   [flap]  = kickstand flap        [coupon] = 4 hinge test coupon (uses the same hinge values)
# check_params() (below) refuses to build if a combination will not fit - read its message.

# ---- phone / base case ----
PH_W, PH_L, PH_T = 75.5, 163.7, 8.8     # phone width, length, thickness. Drives the cavity size of all 3 parts.
CLR        = 0.35                        # [shell][frame] gap between phone and cavity, per side. Raise if the phone is tight.
CORNER_R   = 9.0                         # phone corner radius (assumed). Rounds the cavity / outer corners of all parts.
WALL       = 1.8                         # [shell][frame] side wall thickness around the phone.
FLOOR      = 3.0                         # [shell] back floor thickness (was 1.6). Raising/lowering it moves the phone and
                                         #   everything around it up/down together; fit gaps do not change. Must hold the
                                         #   hinge barrel: FLOOR >= HINGE_OD + MIN_HINGE_SKIN (checked).
SLEEVE_T   = 2.4                         # [sleeve] TPU wall thickness.
SLEEVE_GAP = 0.15                        # [sleeve] gap between the PETG case and the TPU sleeve pocket. Raise if the sleeve is too tight.
SLEEVE_OPEN  = 0.6                       # [sleeve] front and back opening inset.
RIM_T        = 1.4                       # [sleeve] back rim thickness.
FRONT_LIP_T  = 1.25                      # [sleeve] front lip thickness.
GROOVES      = True                      # [sleeve] grip grooves on the long sides.
GROOVE_DEPTH = 0.6                       # [sleeve] grip groove depth.

# ---- camera / rear-display window in the back shell [shell]  (the TPU guard follows it, see CAM_GUARD) ----
CAM_W   = 60.0    # [shell] window width (across the phone, X).
CAM_H   = 53.0    # [shell] window height (along the phone, Y).
CAM_X   = 0.0     # [shell] window centre X. 0 = centred on the phone; negative = toward the left edge (front view).
CAM_TOP = 7.0     # [shell] gap from the TOP END of the phone to the window's top edge. Larger = window sits lower.
CAM_R   = 6.0     # [shell] window corner radius.
CAM = dict(cx=CAM_X, cy=PH_L/2 - CAM_TOP - CAM_H/2, hx=CAM_W/2, hy=CAM_H/2, r=CAM_R)   # derived - do not edit

# ---- end openings [shell][frame][sleeve] ----
# X = opening centre measured from the phone centre (+X = right seen from the front, phone upright).
# W = full width, H = full height. Openings are centred at the height END_DZ above the floor.
USB_X,  USB_W,  USB_H  = -2.5, 17.0, 6.8     # bottom: USB-C
SPK_X,  SPK_W,  SPK_H  = 18.5, 17.0, 5.0     # bottom: 5-hole speaker
SIM_X,  SIM_W,  SIM_H  = -23.0, 18.0, 5.0    # bottom: SIM tray
MIC3_X, MIC3_W, MIC3_H = -6.6, 13.0, 5.0     # top: 3-hole speaker/mic
MIC_X,  MIC_W,  MIC_H  = 24.0, 6.0, 4.0      # top: small mic hole
END_CUTS = [(USB_X,  -1, USB_W/2,  USB_H/2),     # (x centre, end, half-width, half-height); end -1 = bottom, +1 = top
            (SPK_X,  -1, SPK_W/2,  SPK_H/2),
            (SIM_X,  -1, SIM_W/2,  SIM_H/2),
            (MIC3_X, +1, MIC3_W/2, MIC3_H/2),
            (MIC_X,  +1, MIC_W/2,  MIC_H/2)]   # derived - edit the named values above
# [shell][frame] side-button slots and [sleeve] button covers: (side, start, end), start/end measured from
# the TOP END of the phone. side +1 = right edge, -1 = left edge (seen from the front).
SLOTS = [(+1, 46.5, 61.5),    # right side, upper button
         (+1, 68.5, 84.5),    # right side, lower button
         (-1, 51.5, 80.5)]    # left side, volume rocker
SLOT_HZ = 3.5                 # [shell][frame] slot half-height; [sleeve] button-cover size follows it.
MEMBRANE = 1.2                # [sleeve] TPU left over each button (thinner = softer press, but weaker).
BUMP     = 0.6                # [sleeve] how far each button cover stands out from the sleeve side.
NUB_GAP  = 0.5                # [sleeve] gap between the nub tip and the phone's side (0 = touching the button).
LIP_INSET = 2.2               # [frame] how far the front lip covers the screen edge (screen window inset).
LIP_R     = 7.0               # [frame] corner radius of the screen window.

# ---- phone-relative heights: offsets ABOVE THE FLOOR TOP (= the phone's back) ----
# These keep the case features in the same place on the phone whatever FLOOR is.
# [original absolute value when FLOOR was 1.6 in brackets]
SLOT_DZ   = 4.4    # [shell][frame] side-slot centre, [sleeve] button cover + nub centre   [SLOT_Z 6.0]
END_DZ    = 4.4    # [shell][frame][sleeve] end-cut centre height                           [6.0]
SPLIT_DZ  = 4.8    # [shell] top of the outer wall = where the tongue starts                 [SPLIT 6.4]
TONGUE_DZ = 7.0    # [shell] top of the tongue that the frame band slides over               [TONGUE 8.6]
BAND0_DZ  = 4.9    # [frame] bottom of the band that overlaps the shell tongue               [BAND0 6.5]
BAND1_DZ  = 7.2    # [frame] top of that band                                                 [BAND1 8.8]
GROOVE_DZ = 4.4    # [sleeve] grip-groove centre (grooves are 20 tall, so full height)       [6.0]

# ---- kickstand: print-in-place flap cut out of the back-shell floor ----
KICKSTAND   = True           # [shell] True = build the flap + hinge. False = plain floor.
KS_YC       = -10.0          # [flap] door centre along Y (+Y = toward the top of the phone). Moves the whole door -
                             #   flap, hinge, detents, finger pull - together.
KS_LEN      = 50.0           # [flap] door length along Y = hinge length. Keep the top edge >= 3 mm below the
                             #   camera window (checked).
KS_X        = 0.0            # [flap] X of the hinge axis (0 = phone centre line, + = toward the right edge).
KS_W        = 35.0           # [flap] door width: hinge axis to the free edge. Keep the free edge >= 3 mm from the
                             #   cavity wall incl. detent + flex slot (checked).
KS_Y0, KS_Y1 = KS_YC - KS_LEN/2, KS_YC + KS_LEN/2   # derived - door ends along Y
KS_XF        = KS_X + KS_W                           # derived - x of the free edge
KS_GAP      = 0.40           # [flap] DOOR GAP: flap <-> floor on the 3 free sides. Raise if the edges fuse.
                             #   (Hinge gaps are separate: HINGE_CLR radial, HINGE_AX between knuckles, PIN_CLR pins.)
HINGE_OD    = 2.8            # [flap][coupon] knuckle barrel diameter. Bigger = stronger, but needs a thicker FLOOR.
HINGE_Z     = HINGE_OD / 2   # [flap] hinge axis height above the back face (barrel bottom sits on the bed). Leave as is.
HINGE_CLR   = 0.35           # [flap][coupon] TUNE: radial gap barrel <-> floor pocket and flap <-> floor knuckle.
                             #   Raise to 0.40-0.45 if the hinge prints fused; lower to 0.30 if very sloppy.
HINGE_AX    = 0.35           # [flap][coupon] TUNE: axial gap between neighbouring knuckles. Raise with HINGE_CLR.
PIN_D       = 1.4            # [flap][coupon] cone-pin base diameter (45 deg cones on the floor knuckles).
PIN_CLR     = 0.35           # [flap][coupon] TUNE: gap between pin cone and socket cone. Raise with HINGE_CLR,
                             #   but going above 0.35 also needs PIN_D = 1.2 (else the socket wall is too thin).
                             #   Socket wall left = HINGE_OD/2 - PIN_D/2 - PIN_CLR*1.414 (checked).
PIN_TIP_R   = 0.10           # [flap] pin cone tip is blunted to this radius (cleaner mesh). Leave as is.
SOCKET_TIP_R = 0.20          # [flap] socket cone tip blunted to this radius; tip-to-tip gap stays ~0.40. Leave as is.
N_KNUCKLES  = 5              # [flap] number of knuckles, odd: floor, flap, floor, flap, floor. Knuckle length
                             #   = (hinge length - 2*STOP_LEN - gaps) / N_KNUCKLES (~8 mm now).
STOP_LEN    = 4.0            # [flap] length of each V-stop segment (one at each end of the hinge). Longer =
                             #   stronger stop but shorter knuckles.
STOP_DEG    = 55.0           # [flap] opening angle of the hard stop (V faces meet flat at this angle).
                             #   Below ~40 deg the phone's weight can fold the flap shut; higher = phone leans back more.
KNUCKLE_TRIM = 1.0           # [flap] flap plate next to each flap knuckle is trimmed to the barrel radius for
                             #   x < this, so its bottom edge does not swing into the floor. Leave as is.
STOP_SLIT   = HINGE_CLR      # [flap] slit width above the axis in the V-stop segments. Follows HINGE_CLR; leave as is.
STOP_R0     = HINGE_CLR / (2*math.sin(math.radians(STOP_DEG/2))) + 0.03   # [flap] relief radius at the V apex;
                             #   sized from HINGE_CLR so the apex gap is never under it. Leave as is.
DETENT_INTERF = 0.30         # [flap] TUNE: how far the detent ledge overlaps the floor lip. Raise to 0.5-0.6
                             #   if the flap falls open; lower if it is too hard to open.
DETENT_Z0   = 1.2            # [flap] height on the free edge where the detent ledge's 45 deg face starts.
DETENT_LEN  = 6.0            # [flap] length of each detent ledge along Y.
DETENT_DY   = (-14.0, 14.0)  # [flap] Y of the two detent ledges, measured from the door centre KS_YC (keep them away
                             #   from the finger pull).
DETENT_YS   = tuple(KS_YC + d for d in DETENT_DY)   # derived - absolute Y of the detent ledges
FLEX_LEN    = 14.0           # [shell] length of the through-slot behind each detent lip (lets the lip spring).
                             #   Set 0 for no slot (stiffer detent).
FLEX_BEAM   = 1.4            # [shell] width of the springy floor strip between the free-edge gap and the slot.
FLEX_SLOT   = 0.5            # [shell] width of the flex slot.
SCOOP_STYLE = "pull"         # [flap][shell] how you open the flap:
                             #   "pull"    = James's finger pull: a curved lip on the flap edge + a relief in the floor
                             #   "chamfer" = original nail scoop: 45 deg chamfers on the flap edge and the floor edge
SCOOP_DY    = 0.0            # [flap][shell] Y of the finger pull / nail scoop on the free edge, from the door centre KS_YC.
SCOOP_Y     = KS_YC + SCOOP_DY   # derived - absolute Y
SCOOP_W     = 12.0           # [flap][shell] length of the finger pull / scoop along the edge.
SCOOP_D     = 1.2            # [flap][shell] "chamfer" style only: chamfer depth.
PULL_OUT    = 0.842          # [flap] "pull" style: how far the lip sticks out past the flap edge (middle of the arc).
PULL_T      = 0.762          # [flap] "pull" style: lip thickness from the back face (0.03").
PULL_FILLET = 0.508          # [flap] "pull" style: concave fillet blending the lip top into the flap edge (0.02").
                             #   The floor opposite the lip gets a 45 deg relief that keeps KS_GAP clearance to it.

# ---- TPU feet on the +X long edge (the phone stands on these in landscape) ----
FEET       = True            # [sleeve] True = add the feet.
FOOT_YS    = (58.0, -58.0)   # [sleeve] Y centres of the two feet (now y 49..67 and -67..-49). Keep |y| > 45
                             #   (grip grooves) and away from the corners.
FOOT_LEN   = 18.0            # [sleeve] length of each foot along Y.
FOOT_PROUD = 1.0             # [sleeve] how far each foot stands out from the side wall (button covers stand 0.6).
FOOT_R     = 0.9             # [sleeve] rounding on the foot's outer edges.

# ---- TPU camera / rear-display guard (James's Onshape edit, 3_outer_sleeve1.step) ----
# A TPU frame in the sleeve's back opening around the shell's camera window, tied to the back rim by
# three tabs. It sits under the shell back face like the rim, so it does NOT move when FLOOR changes.
CAM_GUARD  = True                  # [sleeve] True = add the guard.
GUARD_CX, GUARD_CY = 0.0, 48.5     # [sleeve] guard opening centre. (Shell window CAM is at cy 48.35;
                                   #   set GUARD_CY = 48.35 to line them up exactly.)
GUARD_HX, GUARD_HY = 30.0, 26.5    # [sleeve] guard opening half-width / half-height (= CAM window).
GUARD_R    = 6.0                   # [sleeve] guard opening corner radius.
GUARD_W    = 2.794                 # [sleeve] width of the frame band around the opening.
GUARD_T    = 1.5                   # [sleeve] guard thickness from the sleeve's outer back face. The rim is 1.4, so
                                   #   1.5 presses 0.1 into the shell back (light squeeze). Use 1.4 for flush.
GUARD_TAB_W = 10.796               # [sleeve] width of the two side tabs.
GUARD_TOP_TAB_W = 10.794           # [sleeve] width of the top tab.
GUARD_SIDE_TAB_Y = 48.5            # [sleeve] Y centre of the side tabs (they run out to the rim opening).
GUARD_TOP_TAB_X  = 0.0             # [sleeve] X centre of the top tab (runs out to the rim opening).
GUARD_FOLLOWS_CAM = True           # [sleeve] True = guard opening, centre and tabs follow the shell window (CAM_*), so
                                   #   you only change the window once. False = use the GUARD_* numbers above as written.
if GUARD_FOLLOWS_CAM:              # derived
    GUARD_CX, GUARD_CY, GUARD_HX, GUARD_HY, GUARD_R = CAM['cx'], CAM['cy'], CAM['hx'], CAM['hy'], CAM['r']
    GUARD_SIDE_TAB_Y, GUARD_TOP_TAB_X = CAM['cy'], CAM['cx']

# ---- safety-check limits used by check_params() ----
MIN_HINGE_SKIN   = 0.20      # floor left above the hinge barrel (keeps the phone off the moving barrels)
MIN_SOCKET_WALL  = 0.15      # barrel wall left around the socket mouth
MIN_CLEAR_TO_WALL = 3.0      # flap/detent/slot distance from the cavity wall and the camera window

# ---- output ----
OUT_DIR    = "out"           # folder the files are written to ("." = same folder as the script)
STL_TOL    = 0.01            # STL linear tolerance (mm). Smaller = finer, bigger files.
STL_ANG    = 0.1             # STL angular tolerance (radians).

# ============================================================== DERIVED (base case)
cw, cl, cr = PH_W/2 + CLR, PH_L/2 + CLR, CORNER_R + CLR


def check_params(floor=FLOOR, kick=KICKSTAND):
    """Stop with a clear message if the parameters cannot work together."""
    errs = []
    if kick:
        skin = floor - HINGE_OD
        if skin < MIN_HINGE_SKIN - 1e-9:
            errs.append(f"FLOOR {floor} is too thin for HINGE_OD {HINGE_OD}: {skin:.2f} mm left above the barrel, "
                        f"need >= {MIN_HINGE_SKIN}. Raise FLOOR to >= {HINGE_OD + MIN_HINGE_SKIN:.2f} or reduce HINGE_OD.")
        wall = HINGE_OD/2 - (PIN_D/2 + PIN_CLR*math.sqrt(2))
        if wall < MIN_SOCKET_WALL - 1e-9:
            errs.append(f"Socket wall {wall:.2f} mm < {MIN_SOCKET_WALL}: HINGE_OD {HINGE_OD} too small for PIN_D {PIN_D} "
                        f"with PIN_CLR {PIN_CLR}. Increase HINGE_OD or reduce PIN_D / PIN_CLR.")
        if PIN_D/2 > HINGE_Z - 0.2:
            errs.append(f"PIN_D {PIN_D} too large for a barrel axis at {HINGE_Z:.2f} above the back face.")
        rel = HINGE_CLR / (2*math.sin(math.radians(STOP_DEG/2)))
        if STOP_R0 < rel - 1e-9:
            errs.append(f"STOP_R0 {STOP_R0} < {rel:.2f}: the V-stop apex gap would be under HINGE_CLR. Raise STOP_R0.")
        if not (0 < STOP_DEG < 90):
            errs.append(f"STOP_DEG {STOP_DEG} must be between 0 and 90.")
        k = (KS_Y1 - KS_Y0 - 2*STOP_LEN - (N_KNUCKLES + 1)*HINGE_AX) / N_KNUCKLES
        if N_KNUCKLES % 2 == 0 or N_KNUCKLES < 3:
            errs.append(f"N_KNUCKLES {N_KNUCKLES} must be odd and >= 3 (floor knuckles at both ends).")
        if k < 3.0:
            errs.append(f"Knuckles would be only {k:.2f} mm long. Lengthen the flap, shorten STOP_LEN or use fewer knuckles.")
        if DETENT_Z0 + KS_GAP + DETENT_INTERF > floor - 0.3:
            errs.append(f"Detent ledge does not fit in FLOOR {floor}: lower DETENT_Z0 or DETENT_INTERF.")
        if DETENT_Z0 + KS_GAP - HINGE_CLR*math.sqrt(2) < 0.4:
            errs.append(f"Floor lip under the detent would be thinner than 0.4 mm: raise DETENT_Z0.")
        if SCOOP_STYLE == "chamfer" and SCOOP_D > floor - 1.0:
            errs.append(f"SCOOP_D {SCOOP_D} leaves less than 1 mm of flap at the scoop. Reduce SCOOP_D.")
        if SCOOP_STYLE == "pull":
            relief_top = PULL_OUT + PULL_T + KS_GAP*math.sqrt(2) - KS_GAP
            if relief_top > floor - 0.8:
                errs.append(f"Finger-pull relief in the floor reaches {relief_top:.2f} mm up the edge; need <= FLOOR-0.8. "
                            f"Reduce PULL_OUT or PULL_T.")
            if PULL_T + PULL_FILLET > floor - 0.5:
                errs.append("PULL_T + PULL_FILLET too tall for the floor.")
            if KS_XF + PULL_OUT + PULL_T + KS_GAP*math.sqrt(2) > cw - 0.6:
                errs.append("Finger-pull relief reaches the sleeve opening / cavity wall. Reduce PULL_OUT.")
        if SCOOP_STYLE not in ("pull", "chamfer"):
            errs.append(f'SCOOP_STYLE must be "pull" or "chamfer".')
        for yc in DETENT_YS:
            if abs(yc - SCOOP_Y) < (SCOOP_W + DETENT_LEN)/2 + 1.0:
                errs.append(f"Detent at y={yc} overlaps the finger pull / scoop at y={SCOOP_Y}. Move one of them.")
        edge = KS_XF + KS_GAP + (FLEX_BEAM + FLEX_SLOT if FLEX_LEN > 0 else KS_GAP + DETENT_INTERF + HINGE_CLR)
        if cw - KS_XF < MIN_CLEAR_TO_WALL - 1e-9:
            errs.append(f"Flap free edge KS_XF {KS_XF} is {cw - KS_XF:.2f} mm from the cavity wall (x={cw:.2f}); "
                        f"need >= {MIN_CLEAR_TO_WALL}.")
        if edge > cw - 0.5:
            errs.append(f"Detent/flex slot reaches x={edge:.2f}, too close to the cavity wall at x={cw:.2f}.")
        if KS_W < 12.0:
            errs.append(f"Door width KS_W {KS_W} is under 12 mm.")
        if KS_X - 3.0 < -(cw - MIN_CLEAR_TO_WALL) + 1e-9:
            errs.append(f"Hinge zone (KS_X {KS_X}) is too close to the left cavity wall; move KS_X toward +X.")
        for yc in DETENT_YS:
            if yc - DETENT_LEN/2 < KS_Y0 + 1.0 or yc + DETENT_LEN/2 > KS_Y1 - 1.0:
                errs.append(f"Detent ledge at y={yc:.1f} does not sit inside the door (y {KS_Y0:.1f}..{KS_Y1:.1f}). "
                            f"Adjust DETENT_DY or KS_LEN.")
        if SCOOP_Y - SCOOP_W/2 < KS_Y0 + 1.0 or SCOOP_Y + SCOOP_W/2 > KS_Y1 - 1.0:
            errs.append(f"Finger pull at y={SCOOP_Y:.1f} does not sit inside the door (y {KS_Y0:.1f}..{KS_Y1:.1f}). "
                        f"Adjust SCOOP_DY, SCOOP_W or KS_LEN.")
        cam_y0 = CAM['cy'] - CAM['hy']
        if cam_y0 - (KS_Y1 + KS_GAP) < MIN_CLEAR_TO_WALL - 1e-9:
            errs.append(f"Flap top (KS_Y1 {KS_Y1} + gap) is {cam_y0 - KS_Y1 - KS_GAP:.2f} mm from the camera window "
                        f"(y={cam_y0:.2f}); need >= {MIN_CLEAR_TO_WALL}.")
        if KS_Y0 - KS_GAP < -(cl - MIN_CLEAR_TO_WALL):
            errs.append(f"Flap bottom KS_Y0 {KS_Y0} is too close to the bottom cavity wall.")
        if KS_XF + KS_GAP + DETENT_INTERF > cw - 0.6:
            errs.append("Flap would not fit inside the sleeve back opening.")
    # camera window and guard
    if CAM['hx'] < 5 or CAM['hy'] < 5:
        errs.append(f"Camera window {2*CAM['hx']:.1f} x {2*CAM['hy']:.1f} mm is too small (need >= 10 x 10).")
    if abs(CAM['cx']) + CAM['hx'] > cw - 2.0 + 1e-9:
        errs.append(f"Camera window reaches x={abs(CAM['cx']) + CAM['hx']:.1f}; it must stay >= 2 mm inside the cavity "
                    f"wall (x={cw:.1f}). Reduce CAM_W or move CAM_X toward 0.")
    if CAM['cy'] + CAM['hy'] > cl - 2.0 + 1e-9:
        errs.append(f"Camera window top edge is {cl - CAM['cy'] - CAM['hy']:.1f} mm from the top cavity wall; need >= 2. "
                    f"Increase CAM_TOP or reduce CAM_H.")
    if CAM['cy'] - CAM['hy'] < -(cl - 2.0):
        errs.append("Camera window runs into the bottom cavity wall. Reduce CAM_H.")
    if CAM_GUARD:
        ow, ol = cw - SLEEVE_OPEN, cl - SLEEVE_OPEN                 # sleeve back-opening half sizes
        if abs(GUARD_CX) + GUARD_HX + GUARD_W > ow - 1.0 + 1e-9:
            errs.append(f"TPU camera guard reaches x={abs(GUARD_CX) + GUARD_HX + GUARD_W:.1f}; it must stay >= 1 mm inside "
                        f"the sleeve back opening (x={ow:.1f}). Reduce the window / GUARD_W.")
        if GUARD_CY + GUARD_HY + GUARD_W > ol - 1.0 + 1e-9:
            errs.append(f"TPU camera guard reaches y={GUARD_CY + GUARD_HY + GUARD_W:.1f}; it must stay >= 1 mm inside the "
                        f"sleeve back opening (y={ol:.1f}). Increase CAM_TOP or reduce CAM_H / GUARD_W.")
        if kick and GUARD_CY - GUARD_HY - GUARD_W < KS_Y1 + KS_GAP + 1.0:
            errs.append("TPU camera guard would sit on the kickstand door's swing area. Shorten the door or raise the window.")
    if FEET and any(abs(y) - FOOT_LEN/2 < 45 for y in FOOT_YS):
        errs.append(f"A foot overlaps the grip-groove zone (|y| < 45). Move FOOT_YS outward or shorten FOOT_LEN.")
    if errs:
        raise ValueError("Parameter check failed:\n  - " + "\n  - ".join(errs))


def heights(floor):
    h = dict(FLOOR=floor)
    h['CAV_Z0'] = floor
    h['CAV_Z1'] = floor + PH_T + 0.4
    h['TOP_Z']  = h['CAV_Z1'] + 1.2
    h['SPLIT'], h['TONGUE'] = floor + SPLIT_DZ, floor + TONGUE_DZ
    h['BAND0'], h['BAND1']  = floor + BAND0_DZ, floor + BAND1_DZ
    h['SLOT_Z'] = floor + SLOT_DZ
    h['END_Z']  = floor + END_DZ
    return h


def rr(off, z0, z1, dx=0.0, dy=0.0, r=None, hw=None, hl=None):
    """Rounded-rect prism: cavity profile offset by `off`, from z0 to z1."""
    w = (cw + off) if hw is None else hw
    l = (cl + off) if hl is None else hl
    rad = (cr + off) if r is None else r
    return (cq.Workplane("XY").workplane(offset=z0).center(dx, dy)
            .rect(2*w, 2*l).extrude(z1 - z0).edges("|Z").fillet(rad))


def slot(d, axis):
    b = cq.Workplane("XY").box(2*d['hx'], 2*d['hy'], 2*d['hz']).edges(f"|{axis}").fillet(d['r'])
    return b.translate((d['cx'], d['cy'], d['cz']))


def end_cuts(h):
    cut = None
    for cx, end, hx, hz in END_CUTS:
        c = slot(dict(cx=cx, cy=end*86.0, cz=h['END_Z'], hx=hx, hy=6.5, hz=hz, r=1.5), "Y")
        cut = c if cut is None else cut.union(c)
    return cut


def slot_cuts(h):
    cut = None
    for side, d0, d1 in SLOTS:
        yh, yl = PH_L/2 - d0, PH_L/2 - d1
        c = slot(dict(cx=side*42.0, cy=(yh+yl)/2, cz=h['SLOT_Z'], hx=5.5, hy=(yh-yl)/2,
                      hz=SLOT_HZ, r=1.5), "X")
        cut = c if cut is None else cut.union(c)
    return cut


def side_cuts(h):
    return end_cuts(h).union(slot_cuts(h))


# ============================================================== KICKSTAND HELPERS
def prism_xz(pts, y0, y1):
    """Polygon given in (X, Z) extruded along Y from y0 to y1."""
    return cq.Workplane("XZ", origin=(0, y1, 0)).polyline(pts).close().extrude(y1 - y0)


def cyl_y(x, z, r, y0, y1):
    return cq.Workplane("XZ", origin=(0, y1, 0)).center(x, z).circle(r).extrude(y1 - y0)


def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1-x0, y1-y0, z1-z0).translate(((x0+x1)/2, (y0+y1)/2, (z0+z1)/2))


def teardrop_y(r, y0, y1, za):
    """Clearance pocket around a barrel: circle + 45 deg roof (self-supporting, point up)."""
    s = 1/math.sqrt(2)
    tri = prism_xz([(-r*s, za + r*s), (0, za + r*math.sqrt(2)), (r*s, za + r*s), (0, za)], y0, y1)
    return cyl_y(0, za, r, y0, y1).union(tri)


def hinge_layout(y0, y1, n):
    k = (y1 - y0 - 2*STOP_LEN - (n + 1)*HINGE_AX) / n
    segs, y = [('stop', y0, y0 + STOP_LEN)], y0 + STOP_LEN
    for i in range(n):
        segs.append(('gap', y, y + HINGE_AX)); y += HINGE_AX
        segs.append(('floor' if i % 2 == 0 else 'flap', y, y + k)); y += k
    segs.append(('gap', y, y + HINGE_AX)); y += HINGE_AX
    segs.append(('stop', y, y1))
    return segs, k


def kickstand(shell, floor, y0, y1, xf, n_knuckles=N_KNUCKLES, detent_ys=DETENT_YS,
              scoop_y=SCOOP_Y, xh0=-3.0):
    """Cut a hinged flap out of the floor of `shell`. Returns (shell_with_hinge, flap)."""
    F, ZA, R = floor, HINGE_Z, HINGE_OD/2
    RC = R + HINGE_CLR                    # clearance radius around a barrel
    XJ = RC                               # x where the hinge zone joins the main flap plate
    a = math.radians(STOP_DEG/2)          # V half angles (each face 27.5 deg from vertical)
    xb = ZA*math.tan(a)                   # V face x at the bed
    segs, _ = hinge_layout(y0, y1, n_knuckles)

    # 1. clear the flap pocket (3 sides + hinge zone)
    shell = shell.cut(box(xh0, xf + KS_GAP, y0 - KS_GAP, y1 + KS_GAP, -1, F + 0.5))

    floor_parts, flap_parts = [], [box(XJ, xf, y0, y1, 0, F)]
    for kind, s0, s1 in segs:
        if kind == 'stop':
            f0 = s0 - KS_GAP if s0 == y0 else s0          # floor stop profile also fills the end gap strip
            f1 = s1 + KS_GAP if s1 == y1 else s1
            fl = prism_xz([(xh0, ZA), (-STOP_SLIT/2, ZA), (-STOP_SLIT/2, F), (xh0, F)], f0, f1)
            fl = fl.union(prism_xz([(xh0, 0), (-xb, 0), (0, ZA), (xh0, ZA)], f0, f1))
            fl = fl.cut(cyl_y(0, ZA, STOP_R0, f0 - 1, f1 + 1))
            fp = prism_xz([(STOP_SLIT/2, ZA), (XJ + 0.2, ZA), (XJ + 0.2, F), (STOP_SLIT/2, F)], s0, s1)
            fp = fp.union(prism_xz([(0, ZA), (XJ + 0.2, ZA), (XJ + 0.2, 0), (xb, 0)], s0, s1))
            fp = fp.cut(cyl_y(0, ZA, STOP_R0, s0 - 1, s1 + 1))
            floor_parts.append(fl); flap_parts.append(fp)
        elif kind == 'floor':
            floor_parts.append(box(xh0, 0, s0, s1, 0, F).union(cyl_y(0, ZA, R, s0, s1)))
        else:   # 'gap' or 'flap'
            floor_parts.append(box(xh0, 0, s0, s1, 0, F).cut(teardrop_y(RC, s0 - 0.01, s1 + 0.01, ZA)))
            if kind == 'flap':
                # plate next to the barrel is trimmed back to the barrel radius near the bed, so its
                # bottom edge does not swing into the floor pocket as the flap opens
                plate = box(0, XJ + 0.2, s0, s1, 0, F).cut(box(-0.1, KNUCKLE_TRIM, s0 - 0.1, s1 + 0.1, -0.1, ZA))
                flap_parts.append(plate.union(cyl_y(0, ZA, R, s0, s1)))

    # 2. cone pins on floor knuckles, matching sockets in flap knuckles
    rp = PIN_D/2
    rs = rp + PIN_CLR*math.sqrt(2)
    sockets = []
    for i, (kind, s0, s1) in enumerate(segs):
        if kind != 'flap':
            continue
        for face, d in ((s0, -1), (s1, +1)):        # d = direction from flap face toward floor knuckle
            yfl = face + d*HINGE_AX                  # floor knuckle face
            pin = cq.Solid.makeCylinder(rp, HINGE_AX, cq.Vector(0, yfl, ZA), cq.Vector(0, -d, 0))
            cone = cq.Solid.makeCone(rp, PIN_TIP_R, rp - PIN_TIP_R, cq.Vector(0, face, ZA), cq.Vector(0, -d, 0))
            floor_parts.append(cq.Workplane().add(pin.fuse(cone)))
            sockets.append(cq.Solid.makeCone(rs + 0.05, SOCKET_TIP_R, rs + 0.05 - SOCKET_TIP_R,
                                             cq.Vector(0, face + d*0.05, ZA), cq.Vector(0, -d, 0)))

    flap = flap_parts[0]
    for p in flap_parts[1:]:
        flap = flap.union(p)
    for s in sockets:
        flap = flap.cut(cq.Workplane().add(s))
    for p in floor_parts:
        shell = shell.union(p)

    # 3. detent: ledge on the flap free edge, notch + flex slot in the floor
    h = KS_GAP + DETENT_INTERF
    for yc in detent_ys:
        d0, d1 = yc - DETENT_LEN/2, yc + DETENT_LEN/2
        flap = flap.union(prism_xz([(xf - 0.01, DETENT_Z0), (xf + h, DETENT_Z0 + h),
                                    (xf + h, F), (xf - 0.01, F)], d0, d1))
        e = KS_GAP
        zl = DETENT_Z0 + KS_GAP - HINGE_CLR*math.sqrt(2)    # floor lip top: 45 deg face offset by HINGE_CLR
        notch = prism_xz([(xf + e - 0.01, zl), (xf + h + HINGE_CLR, zl + (h + HINGE_CLR - e)),
                          (xf + h + HINGE_CLR, F + 0.5), (xf + e - 0.01, F + 0.5)],
                         d0 - HINGE_CLR, d1 + HINGE_CLR)
        shell = shell.cut(notch)
        if FLEX_LEN > 0:
            xs = xf + KS_GAP + FLEX_BEAM
            shell = shell.cut(box(xs, xs + FLEX_SLOT, yc - FLEX_LEN/2, yc + FLEX_LEN/2, -1, F + 0.5))

    # 4. opening feature on the free edge
    if scoop_y is not None and SCOOP_STYLE == "chamfer":       # nail scoop: matching 45 deg chamfers
        q0, q1 = scoop_y - SCOOP_W/2, scoop_y + SCOOP_W/2
        flap = flap.cut(prism_xz([(xf - SCOOP_D, -0.01), (xf + 0.01, -0.01), (xf + 0.01, SCOOP_D)], q0, q1))
        xe = xf + KS_GAP
        shell = shell.cut(prism_xz([(xe - 0.01, -0.01), (xe + SCOOP_D, -0.01), (xe - 0.01, SCOOP_D)], q0, q1))
    elif scoop_y is not None and SCOOP_STYLE == "pull":        # James's finger pull
        q0, q1 = scoop_y - SCOOP_W/2, scoop_y + SCOOP_W/2
        c, s_ = SCOOP_W/2, PULL_OUT
        Rp = (c*c + s_*s_) / (2*s_)                            # plan-view arc radius through the chord ends
        plan = (cq.Workplane("XY").center(xf + s_ - Rp, scoop_y).circle(Rp).extrude(PULL_T + PULL_FILLET + 0.5)
                .intersect(box(xf - 0.01, xf + s_ + 0.1, q0, q1, 0, PULL_T + PULL_FILLET + 0.5)))
        xr, zr = xf + PULL_FILLET, PULL_T + PULL_FILLET        # fillet centre (XZ)
        n = 12
        arc = [(xr - PULL_FILLET*math.cos(math.radians(90*i/n)), zr - PULL_FILLET*math.sin(math.radians(90*i/n)))
               for i in range(n + 1)]                          # from (xf, zr) round to (xr, PULL_T)
        prof = [(xf - 0.01, 0), (xf + s_ + 0.2, 0), (xf + s_ + 0.2, PULL_T)] + arc[::-1] + [(xf - 0.01, zr)]
        flap = flap.union(plan.intersect(prism_xz(prof, q0 - 0.1, q1 + 0.1)))
        # floor relief: 45 deg face kept KS_GAP (normal) away from the lip's outer top corner
        cc = xf + s_ + PULL_T + KS_GAP*math.sqrt(2)
        xe = xf + KS_GAP
        shell = shell.cut(prism_xz([(xe - 0.01, -0.01), (cc + 0.01, -0.01), (xe - 0.01, cc - xe + 0.01)],
                                   q0 - KS_GAP, q1 + KS_GAP))
    return shell, flap


# ============================================================== BUILD
def build(floor=FLOOR, kick=KICKSTAND, feet=FEET, guard=CAM_GUARD):
    """Returns dict of assembled-position solids plus print-oriented versions."""
    check_params(floor, kick)
    h = heights(floor)
    out = dict(h=h)
    # ---- PART 1: BACK SHELL ----
    back = rr(WALL, 0, h['SPLIT']).union(rr(0.8, h['SPLIT'], h['TONGUE']))
    back = back.cut(rr(0, h['CAV_Z0'], floor + 10.4))
    back = back.cut(rr(0, -2, floor + 2.4, dx=CAM['cx'], dy=CAM['cy'], hw=CAM['hx'], hl=CAM['hy'], r=CAM['r']))
    back = back.cut(side_cuts(h))
    flap = None
    if kick:
        back = back.translate((-KS_X, 0, 0))                    # build the hinge at x=0 ...
        back, flap = kickstand(back, floor, KS_Y0, KS_Y1, KS_W)
        back, flap = back.translate((KS_X, 0, 0)), flap.translate((KS_X, 0, 0))   # ... then slide it to KS_X
    out['back'], out['flap'] = back, flap

    # ---- PART 2: FRONT FRAME ----
    upper = rr(WALL, h['BAND1'], h['TOP_Z'])
    band = rr(WALL, h['BAND0'], h['BAND1']).cut(rr(1.0, floor + 3.4, h['BAND1']))
    frame = upper.union(band)
    frame = frame.cut(rr(0, floor + 6.4, h['CAV_Z1']))
    frame = frame.cut(rr(0, h['CAV_Z1'] - 0.5, floor + 12.4, hw=cw - LIP_INSET, hl=cl - LIP_INSET, r=LIP_R))   # screen window
    frame = frame.cut(side_cuts(h))
    out['frame'] = frame
    out['frame_print'] = frame.rotate((0, 0, 0), (0, 1, 0), 180).translate((0, 0, h['TOP_Z']))

    # ---- PART 3: TPU SLEEVE ----
    BACK0 = -RIM_T                                   # back rim (outward lip), relative to shell back face
    FRONT1 = h['TOP_Z'] + SLEEVE_GAP + FRONT_LIP_T
    off_in = WALL + SLEEVE_GAP
    off_out = off_in + SLEEVE_T
    sleeve = rr(off_out, BACK0, FRONT1)
    sleeve = sleeve.cut(rr(off_in, 0.0, h['TOP_Z'] + SLEEVE_GAP))       # pocket for the inner case
    sleeve = sleeve.cut(rr(-SLEEVE_OPEN, BACK0 - 1.6, 0.2))                               # back opening (leaves a rim)
    sleeve = sleeve.cut(rr(-SLEEVE_OPEN, h['TOP_Z'] - 0.5, h['TOP_Z'] + 4))      # front opening
    sleeve = sleeve.cut(end_cuts(h))
    gx = cw + off_out - GROOVE_DEPTH
    for i in (range(-7, 8) if GROOVES else ()):                          # grip grooves, long sides
        for sgn in (-1, 1):
            g = cq.Workplane("XY").box(1.75, 1.8, 20).translate((sgn*(gx + 0.875), i*6.0, floor + GROOVE_DZ))
            sleeve = sleeve.cut(g)
    NUB_TIP = PH_W/2 + NUB_GAP
    xin, xout = cw + off_in, cw + off_out
    for side, d0, d1 in SLOTS:
        yh, yl = PH_L/2 - d0, PH_L/2 - d1
        cy, hy = (yh + yl)/2, (yh - yl)/2
        bl, bh = hy - 1.5, SLOT_HZ - 1.0
        x0 = xout - MEMBRANE
        recess = cq.Workplane("XY").box(4.2, 2*(bl + 2.2), 2*(bh + 1.8)).edges("|X").fillet(1.5)
        sleeve = sleeve.cut(recess.translate((side*(x0 + 2.1), cy, h['SLOT_Z'])))
        bump = cq.Workplane("XY").box(xout + BUMP - x0 + 0.1, 2*bl, 2*bh).edges().fillet(0.9)
        sleeve = sleeve.union(bump.translate((side*(x0 - 0.1 + xout + BUMP)/2, cy, h['SLOT_Z'])))
        nub = cq.Workplane("XY").box(xin + 0.15 - NUB_TIP, 2*bl, 2*bh).edges().fillet(0.9)
        sleeve = sleeve.union(nub.translate((side*(NUB_TIP + xin + 0.15)/2, cy, h['SLOT_Z'])))
    if guard:                                                            # TPU camera / display guard
        z0, z1 = BACK0, BACK0 + GUARD_T
        ow, ol = cw - SLEEVE_OPEN, cl - SLEEVE_OPEN                      # rim opening half sizes
        ring = rr(0, z0, z1, dx=GUARD_CX, dy=GUARD_CY, hw=GUARD_HX + GUARD_W, hl=GUARD_HY + GUARD_W,
                  r=GUARD_R + GUARD_W)
        ring = ring.cut(rr(0, z0 - 1, z1 + 1, dx=GUARD_CX, dy=GUARD_CY, hw=GUARD_HX, hl=GUARD_HY, r=GUARD_R))
        xo = GUARD_CX + GUARD_HX + GUARD_W - 0.01
        for sgn in (-1, 1):
            xa, xb = sorted((sgn*(xo - GUARD_CX) + GUARD_CX, sgn*(ow + 0.01)))
            ring = ring.union(box(xa, xb, GUARD_SIDE_TAB_Y - GUARD_TAB_W/2, GUARD_SIDE_TAB_Y + GUARD_TAB_W/2, z0, z1))
        yo = GUARD_CY + GUARD_HY + GUARD_W - 0.01
        ring = ring.union(box(GUARD_TOP_TAB_X - GUARD_TOP_TAB_W/2, GUARD_TOP_TAB_X + GUARD_TOP_TAB_W/2, yo, ol + 0.01, z0, z1))
        sleeve = sleeve.union(ring)
    if feet:                                                             # TPU feet on the +X edge
        for yc in FOOT_YS:
            foot = (cq.Workplane("XY").box(FOOT_PROUD + 0.5, FOOT_LEN, FRONT1 - BACK0)
                    .faces(">X").edges().fillet(FOOT_R))
            sleeve = sleeve.union(foot.translate((xout + (FOOT_PROUD - 0.5)/2, yc, (BACK0 + FRONT1)/2)))
    out['sleeve'] = sleeve
    out['sleeve_print'] = sleeve.translate((0, 0, -BACK0))
    out['geom'] = dict(BACK0=BACK0, FRONT1=FRONT1, xout=xout, xin=xin, BUMP=BUMP)
    return out


def build_coupon():
    """40 x 20 mm floor section with the same hinge, stop, detent and scoop."""
    check_params()
    _, k = hinge_layout(KS_Y0, KS_Y1, N_KNUCKLES)
    L = 2*STOP_LEN + 3*k + 4*HINGE_AX            # same knuckle length as the real part, 3 knuckles
    xf = 14.0 - (KS_GAP + FLEX_BEAM + FLEX_SLOT + 0.8)
    plate = box(-6, 14, -20, 20, 0, FLOOR)
    return kickstand(plate, FLOOR, -L/2, L/2, xf, n_knuckles=3, detent_ys=(L/2 - 7.5,), scoop_y=-L/2 + 9.0)


def export_all(parts, coupon, out_dir=OUT_DIR):
    os.makedirs(out_dir, exist_ok=True)
    back = parts['back'].val()
    if parts['flap'] is not None:
        back = cq.Compound.makeCompound([back, parts['flap'].val()])   # shell + flap lump (print-in-place)
    cshell, cflap = coupon
    files = {
        "1_back_shell": back,
        "2_front_frame": parts['frame_print'].val(),
        "3_outer_sleeve": parts['sleeve_print'].val(),
        "4_hinge_test_coupon": cq.Compound.makeCompound([cshell.val(), cflap.val()]),
    }
    for name, shp in files.items():
        cq.exporters.export(shp, os.path.join(out_dir, name + ".step"))
        stl = os.path.join(out_dir, name + ".stl")
        cq.exporters.export(shp, stl, tolerance=STL_TOL, angularTolerance=STL_ANG)
        clean_stl(stl)
        print("wrote", name + ".step/.stl")


def clean_stl(path):
    """Optional: drop the zero-area sliver triangles OpenCascade's mesher leaves (needs trimesh)."""
    try:
        import trimesh
    except ImportError:
        return
    m = trimesh.load(path, force="mesh")
    m.merge_vertices(digits_vertex=5)
    m.update_faces(m.nondegenerate_faces(height=1e-7))
    m.remove_unreferenced_vertices()
    m.export(path)


if __name__ == "__main__":
    P = build()
    export_all(P, build_coupon())
