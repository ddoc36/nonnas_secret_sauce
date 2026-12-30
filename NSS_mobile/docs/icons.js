// Line icons of the settings rows (24x24, stroked with the current color). Shared with the desktop app, which ships them as PNGs.
export const ICONS = {
  // biometric: the scan corners of a face reader around a fingerprint
  fingerprint: '<path d="M3 7.5V5a2 2 0 0 1 2-2h2.5M16.5 3H19a2 2 0 0 1 2 2v2.5M21 16.5V19a2 2 0 0 1-2 2h-2.5M7.5 21H5a2 2 0 0 1-2-2v-2.5"/>'
    + '<path d="M8.2 10.4a4.2 4.2 0 0 1 7.6 0"/><path d="M8.6 16.6a8 8 0 0 1-.8-3.4 4.2 4.2 0 0 1 8.4 0c0 .8-.1 1.6-.3 2.3"/>'
    + '<path d="M10.6 17.4a7 7 0 0 1-.6-3.2 2 2 0 0 1 4 0c0 1.1.2 2.1.6 3"/><path d="M12 14.2c0 1.6.3 3 1 4.2"/>',
  // quick unlock: a face inside the scan corners
  face: '<path d="M3 7.5V5a2 2 0 0 1 2-2h2.5M16.5 3H19a2 2 0 0 1 2 2v2.5M21 16.5V19a2 2 0 0 1-2 2h-2.5M7.5 21H5a2 2 0 0 1-2-2v-2.5"/>'
    + '<path d="M9 9.5v1M15 9.5v1"/><path d="M12 9.5v3.6h-1.2"/><path d="M9.2 15.6a4 4 0 0 0 5.6 0"/>',
  // help: a life buoy
  help: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/><path d="M5.7 5.7l3.5 3.5M14.8 14.8l3.5 3.5M18.3 5.7l-3.5 3.5M9.2 14.8l-3.5 3.5"/>',
  // lock when leaving: an arrow going out of a door
  leave: '<path d="M13 4H6.5A1.5 1.5 0 0 0 5 5.5v13A1.5 1.5 0 0 0 6.5 20H13"/><path d="M10 12h9M16.5 9l3 3-3 3"/>',
  // change master password: a key
  password: '<circle cx="7.5" cy="12" r="4"/><path d="M11.5 12H21M17.5 12v3.5M20.5 12v2.5"/>',
  // recovery codes: a card with rows of characters
  codes: '<rect x="3.5" y="4.5" width="17" height="15" rx="2"/><path d="M7 9h2M11 9h2M15 9h2M7 12.5h2M11 12.5h2M15 12.5h2M7 16h2M11 16h2"/>',
  // Google Drive
  cloud: '<path d="M7 18.5H6a4 4 0 0 1-.4-8A6 6 0 0 1 17.3 8.6 4.5 4.5 0 0 1 17.5 18.5z"/>',
  // reset settings: a circular arrow
  reset: '<path d="M4 12a8 8 0 1 0 2.4-5.7"/><path d="M4 4v4.5h4.5"/>',
  // delete everything: a bin
  wipe: '<path d="M4 6.5h16M9.5 6.5V4.5h5v2M6.5 6.5l1 13h9l1-13"/><path d="M10.5 10.5v6M13.5 10.5v6"/>',
  // lock now: a padlock
  lock: '<rect x="5" y="10.5" width="14" height="10" rx="2"/><path d="M8 10.5V7.5a4 4 0 0 1 8 0v3"/><path d="M12 14.5v2.5"/>',
  autolock: '<circle cx="10" cy="11" r="7.5"/><path d="M10 7v4.2l2.6 1.6"/><rect x="14.2" y="15.4" width="7.4" height="5.8" rx="1.2"/>'
    + '<path d="M15.8 15.4v-1.3a2.1 2.1 0 0 1 4.2 0v1.3"/>',
  authenticator: '<rect x="6" y="2.5" width="12" height="19" rx="2.6"/><path d="M12 7.2l3.2 1.3v2.4c0 2.1-1.4 3.6-3.2 4.3-1.8-.7-3.2-2.2-3.2-4.3V8.5z"/>'
    + '<path d="M10.6 11l1 1 1.9-2"/><path d="M10.5 18.6h3"/>',
  autofill: '<rect x="2.5" y="6.5" width="19" height="11" rx="2.5"/><circle cx="7.6" cy="12" r="2.2"/><path d="M9.8 12h7.4M15 12v2.1M17.2 12v1.6"/>',
  language: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3c2.5 2.5 3.8 5.5 3.8 9s-1.3 6.5-3.8 9c-2.5-2.5-3.8-5.5-3.8-9S9.5 5.5 12 3z"/>',
  export: '<path d="M12 3.5v11"/><path d="M7.6 10.2 12 14.6l4.4-4.4"/><path d="M4 15.5v3a2.5 2.5 0 0 0 2.5 2.5h11a2.5 2.5 0 0 0 2.5-2.5v-3"/>',
  import: '<path d="M12 14.6v-11"/><path d="M7.6 7.9 12 3.5l4.4 4.4"/><path d="M4 15.5v3a2.5 2.5 0 0 0 2.5 2.5h11a2.5 2.5 0 0 0 2.5-2.5v-3"/>',
  grow: '<rect x="3.5" y="3.5" width="10" height="10" rx="2.4"/><rect x="16.5" y="3.5" width="4" height="4" rx="1.2"/><rect x="16.5" y="10" width="4" height="4" rx="1.2"/><rect x="3.5" y="16.5" width="4" height="4" rx="1.2"/><path d="M12 20.5h8.5V17"/>',
  backup: '<path d="M6 3.5h8l4.5 4.5v12.5h-12.5z"/><path d="M14 3.5V8h4.5M12 11.5v5M9.8 14.4l2.2 2.2 2.2-2.2"/>',
  search: '<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  pantry: '<rect x="4" y="3.5" width="16" height="17" rx="2.4"/><path d="M4 9.2h16M4 14.8h16M8 6.4v.1M12 6.4v.1M9 12v.1M15 12v.1M8 17.7v.1M13 17.7v.1"/>',
};
