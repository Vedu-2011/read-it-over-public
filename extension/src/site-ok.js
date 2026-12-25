// The teacher's OK for one website. Chrome keeps an OK for the whole extension and for good, but here one OK is for one
// download: every tab asks for itself, never uses an OK that belongs to another tab, and gives its own back when it is done.
const pattern = (url) => new URL(url).origin + "/*";
const lockFor = (site) => `site-ok ${site}`;

/** Chrome reads a site written without a port as that site on every port. */
function covers(site, address) {
  const [ours, theirs] = [new URL(site), new URL(address)];
  return ours.protocol === theirs.protocol && ours.hostname === theirs.hostname && (!ours.port || ours.port === theirs.port);
}

/** Gives one site back, unless a tab that was told yes for it is still downloading (that tab gives it back). */
async function giveBack(site) {
  try {
    await navigator.locks.request(lockFor(site), { ifAvailable: true }, async (lock) => {
      if (lock) await chrome.permissions.remove({ origins: [site] });
    });
  } catch (err) {
    console.error("could not give the permission back", err);
  }
}

/** Gives back every site left over from a tab that was closed too early. */
export async function forgetSites() {
  const { origins = [] } = await chrome.permissions.getAll().catch(() => ({}));
  await Promise.all(origins.map(giveBack));
}

/** Asks Chrome for this one site. Resolves { yes, stillHeld, done }. Call done() when the download is over. */
export async function askChrome(url) {
  const site = pattern(url);
  let letGo;
  const over = new Promise((resolve) => { letGo = resolve; });
  const held = navigator.locks.request(lockFor(site), { mode: "shared" }, () => over);
  const yes = await chrome.permissions.request({ origins: [site] }).catch(() => false);
  return {
    yes,
    site,
    stillHeld: () => chrome.permissions.contains({ origins: [site] }),
    done: async () => {
      letGo();
      await held;
      await giveBack(site);
    },
  };
}

/**
 * Watches the OKs while a download starts. `borrowed(address, redirected)` is true when the file may have come only because
 * of another tab's OK: the caller must not read it. `mine` is the site this download has its own OK for. A download that was
 * passed on shows only its last address, so any other site open meanwhile could have been one of those in between.
 */
export async function watchSites(mine) {
  const open = new Set();
  const add = ({ origins = [] }) => { for (const o of origins) open.add(o); };
  chrome.permissions.onAdded.addListener(add);
  add(await chrome.permissions.getAll());
  return {
    borrowed: async (address, redirected) => {
      const others = [...open].filter((site) => !(mine && covers(mine, site)));
      if (redirected && others.length) return true;
      if (mine && covers(mine, address)) return false;
      return others.some((site) => covers(site, address)) || chrome.permissions.contains({ origins: [pattern(address)] });
    },
    stop: () => chrome.permissions.onAdded.removeListener(add),
  };
}
