// Line icons of the settings rows (24x24, stroked with the current color). Shared with the desktop app, which ships them as PNGs.
export const ICONS = {
  github: '<path transform="scale(1.5)" fill="currentColor" stroke="none" d="M8 0c4.42 0 8 3.58 8 8a8.01 8.01 0 0 1-5.45 7.59c-.4.08-.55-.17-.55-.38 0-.27.01-1.13.01-2.2 0-.75-.25-1.23-.54-1.48 1.78-.2 3.65-.88 3.65-3.95 0-.88-.31-1.59-.82-2.15.08-.2.36-1.02-.08-2.12 0 0-.67-.22-2.2.82a7.4 7.4 0 0 0-4 0c-1.53-1.03-2.2-.82-2.2-.82-.44 1.1-.16 1.92-.08 2.12-.51.56-.82 1.28-.82 2.15 0 3.06 1.86 3.75 3.64 3.95-.23.2-.44.55-.51 1.07-.46.21-1.61.55-2.33-.66-.15-.24-.6-.83-1.23-.82-.67.01-.27.38.01.53.34.19.73.9.82 1.13.16.45.68 1.31 2.69.94 0 .67.01 1.3.01 1.49 0 .21-.15.45-.55.38A8 8 0 0 1 0 8c0-4.42 3.58-8 8-8Z"/>',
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
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M19 5l-1.5 1.5M6.5 17.5L5 19"/>',
  moon: '<path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z"/>',
  browser: '<rect x="3" y="4.5" width="18" height="15" rx="2.5"/><path d="M3 9.5h18M6.5 7h.01M9.5 7h.01"/>',
  search: '<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  pantry: '<rect x="4" y="3.5" width="16" height="17" rx="2.4"/><path d="M4 9.2h16M4 14.8h16M8 6.4v.1M12 6.4v.1M9 12v.1M15 12v.1M8 17.7v.1M13 17.7v.1"/>',
  // drawn on a grid of 84: copy and print (recovery codes), finger and glance (the last question of the first run)
  // correct a name
  pencil: '<path d="M4 20l1-4.5L16 4.5a2 2 0 0 1 3 0l.5.5a2 2 0 0 1 0 3L8.5 19 4 20ZM14.5 6l3.5 3.5"/>',
  // show and hide a password
  eye: '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12Z"/><circle cx="12" cy="12" r="3"/>',
  eye_off: '<path d="M9.9 5.7A9 9 0 0 1 12 5.5C18 5.5 21.5 12 21.5 12A16 16 0 0 1 18.8 15.4M6.3 7.3A15.5 15.5 0 0 0 2.5 12S6 18.5 12 18.5A9 9 0 0 0 16.6 17.2M9.9 9.9A3 3 0 0 0 14.1 14.1M4 4L20 20"/>',
  copy: '<g transform="scale(.2857)" stroke-width="6.5"><rect x="30" y="28" width="42" height="46" rx="7"/><path d="M18 58h-1a6 6 0 0 1-6-6V16a6 6 0 0 1 6-6h32a6 6 0 0 1 6 6v1"/></g>',
  print: '<g transform="scale(.2857)" stroke-width="6.5"><path d="M26 26V9h32v17M22 56h-7a6 6 0 0 1-6-6V32a6 6 0 0 1 6-6h54a6 6 0 0 1 6 6v18a6 6 0 0 1-6 6h-7"/><path d="M22 44h40v32H22zM33 56h18M33 66h10"/></g>',
  bell: '<g transform="scale(.2857)" stroke-width="5.5"><path d="M20 60V38a22 22 0 0 1 44 0v22M12 60h60M35 71a8 8 0 0 0 14 0M42 16V9"/></g>',
  finger: '<g transform="scale(.2857)" stroke-width="5"><path d="M16 50V42a26 26 0 0 1 52 0v8M27 62V42a15 15 0 0 1 30 0v14M42 42v28M57 66v4M20 24a32 32 0 0 1 44 0"/></g>',
  glance: '<g transform="scale(.2857)" stroke-width="5"><path d="M10 26V18a8 8 0 0 1 8-8h8M58 10h8a8 8 0 0 1 8 8v8M74 58v8a8 8 0 0 1-8 8h-8M26 74h-8a8 8 0 0 1-8-8v-8M30 32v6M54 32v6M43 32v13h-4M30 55c7 6 17 6 24 0"/></g>',
  // donation: the logo of PayPal in its own colors, on a white disc
  paypal: '<g stroke="none"><circle cx="12" cy="12" r="12" fill="#fff"/><g transform="translate(4.7 4.7) scale(.61)"><path fill="#0070E0" d="M21.222 6.917a3.35 3.35 0 0 0-.607-.541c-.013.076-.026.175-.041.254-.93 4.778-4.005 7.201-9.138 7.201h-2.19a.563.563 0 0 0-.556.479l-1.187 7.527h-.506l-.24 1.516a.56.56 0 0 0 .554.647h3.882c.46 0 .85-.334.922-.788.06-.26.76-4.852.816-5.09a.932.932 0 0 1 .923-.788h.58c3.76 0 6.705-1.528 7.565-5.946.36-1.847.174-3.388-.777-4.471z"/><path fill="#003087" d="M7.076 21.337H2.47a.641.641 0 0 1-.633-.74L4.944.901C5.026.382 5.474 0 5.998 0h7.46c2.57 0 4.578.543 5.69 1.81 1.01 1.15 1.304 2.42 1.012 4.287-.023.143-.047.288-.077.437-.983 5.05-4.349 6.797-8.647 6.797h-2.19c-.524 0-.968.382-1.05.9l-1.12 7.106z"/></g></g>',
};
