"use client";
import { useEffect } from "react";
import { askForVoices } from "@/lib/voice";

/** Some browsers only load their voices once they are asked, so ask early: the first press then speaks at once. */
export function Voices() {
  useEffect(askForVoices, []);
  return null;
}
