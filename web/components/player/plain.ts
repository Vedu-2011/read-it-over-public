/** Words as they go into the files: one line, with nothing a PDF or a web page can't hold (half of a broken emoji, control characters). */
export const plain = (s: string) => s.toWellFormed().replace(/[\u0000-\u001f\u007f-\u009f\s]+/g, " ").trim();
