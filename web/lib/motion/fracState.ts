/** One plain mutable object shared by GSAP (writes) and the r3f frame loop (reads). No React state, no re-renders.
 *  split: 0 = a stacked fraction 4/4, 1 = the parts in the file's stored order "? 4 4".
 *  leanX / leanY: -1..1, where the pointer is (the fraction leans toward it). */
export const fracState = { split: 0, leanX: 0, leanY: 0, press: 0 };

/** Where each part sits in the two states, in scene units (a "4" is 0.70 units tall). */
export const PART_HOME = {
  top: { x: 0, y: 0.47 },
  bar: { x: 0, y: 0 },
  bot: { x: 0, y: -0.47 },
  q: { x: -0.95, y: 0 },
} as const;
export const PART_SPLIT = {
  top: { x: 0, y: 0 },
  bar: { x: 0, y: -1.1 },
  bot: { x: 0.92, y: 0 },
  q: { x: -0.92, y: 0 },
} as const;
export type PartId = keyof typeof PART_HOME;
/** Camera: z 4.2, vertical field of view 30 degrees -> the frame is about 1.88 units tall. */
export const CAMERA_Z = 3.5;
export const CAMERA_FOV = 30;
export const FRAME_UNITS = 2 * CAMERA_Z * Math.tan(((CAMERA_FOV / 2) * Math.PI) / 180);
