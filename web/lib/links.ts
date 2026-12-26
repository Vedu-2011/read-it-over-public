/** Where this site lives, like "https://example.org". The one place its address is written. While it is empty the pages carry no
 *  share picture, because a share picture needs a full address. */
export const SITE_URL: string = "https://read-it-over.vercel.app";
/** The public code. Empty until the repository is public: every link to it stays hidden while this is empty. */
export const REPO_URL: string = "https://github.com/Vedu-2011/read-it-over-public";
/** What VoiceOver gave, run by run. */
export const VOICEOVER_NOTES = `${REPO_URL}/blob/main/docs/evidence/VOICEOVER.md`;
/** The Chrome extension, built by `npm run zip` in extension/ and copied here by scripts/refresh-engine.sh. */
export const EXTENSION_ZIP = "/downloads/read-it-over-extension.zip";
