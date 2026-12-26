import type { Crop } from "@/lib/pdf";

/** The marks of one piece, cut from the page, in a frame. */
export function Marks({ crop, page, onDrawn, onBroken }: { crop: Crop; page: number; onDrawn?: () => void; onBroken?: () => void }) {
  return (
    <span className="pl-need-marks" style={{ width: crop.width }}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={crop.src} width={crop.width} height={crop.height} onLoad={onDrawn} onError={onBroken} alt={`The marks on page ${page}, in a frame, with what is printed next to them`} />
      {crop.frame && <span className="pl-need-frame" style={{ left: `${crop.frame.left}%`, top: `${crop.frame.top}%`, width: `${crop.frame.width}%`, height: `${crop.frame.height}%` }} aria-hidden="true" data-testid="need-frame" />}
    </span>
  );
}
