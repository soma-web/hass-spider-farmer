// User-facing dashboard strings are deliberately separate from HA backend names.
export const STRINGS = {
  en: {
    greenhouse: "Greenhouse", overview: "Overview", system: "System", live: "Live controller data · interface draft",
    measurements: "Measurements", devices: "Digital devices", outlets: "Outlets", controller: "Controller",
    temperature: "Air temperature", humidity: "Relative humidity", vpd: "VPD", soil_temperature: "Soil temperature",
    soil_moisture: "Soil moisture", soil_ec: "Soil EC", ppfd: "PPFD", co2: "CO₂", light: "Light · digital port",
    blower: "Exhaust fan", fan: "Circulation fan", light_mode: "Operating mode", window: "Daily light window",
    noWindow: "No complete time window reported by the controller.", editWindow: "Edit light window",
    unavailable: "No current reading",
    noDevice: "Greyed-out devices have no current status report.", systemNote: "Account, diagnostics and name management remain on the device page.",
    devicePage: "Device and diagnostics", close: "Close", start: "Start time", end: "End time", brightness: "Brightness",
    save: "Save and activate", cancel: "Cancel", saving: "Sending…", sent: "Command sent. Actual light switching is not yet confirmed.",
    invalid: "Choose different start/end times and brightness from 1 to 100%.", failed: "Could not save the window.",
    windowNote: "Controller local time. An end before the start spans midnight. Save activates the real controller's time-window mode.",
    outlet: "Outlet", confirmOutlet: "Switch this real outlet?", loading: "Loading controls…",
    controlsFailed: "Controls could not be loaded. Reload the page.",
  },
  de: {
    greenhouse: "Gewächshaus", overview: "Übersicht", system: "System", live: "Echte Controllerwerte · Oberflächenentwurf",
    measurements: "Messwerte", devices: "Digitale Geräte", outlets: "Steckdosen", controller: "Controller",
    temperature: "Lufttemperatur", humidity: "Luftfeuchtigkeit", vpd: "VPD", soil_temperature: "Bodentemperatur",
    soil_moisture: "Bodenfeuchte", soil_ec: "Boden-EC", ppfd: "PPFD", co2: "CO₂", light: "Licht · digitaler Anschluss",
    blower: "Abluft", fan: "Umluft", light_mode: "Betriebsmodus", window: "Tägliches Lichtfenster",
    noWindow: "Kein vollständiges Zeitfenster vom Controller gemeldet.", editWindow: "Lichtfenster bearbeiten",
    unavailable: "Kein aktueller Messwert",
    noDevice: "Ausgegraute Geräte haben keinen aktuellen Statusbericht.", systemNote: "Konto, Diagnose und Namensverwaltung bleiben auf der Geräteseite.",
    devicePage: "Gerät und Diagnose", close: "Schließen", start: "Startzeit", end: "Endzeit", brightness: "Helligkeit",
    save: "Speichern und aktivieren", cancel: "Abbrechen", saving: "Wird gesendet…", sent: "Befehl gesendet. Die tatsächliche Lichtschaltung ist noch nicht bestätigt.",
    invalid: "Wähle unterschiedliche Start-/Endzeiten und eine Helligkeit von 1 bis 100 %.", failed: "Das Lichtfenster konnte nicht gespeichert werden.",
    windowNote: "Lokale Controller-Uhrzeit. Ende vor Start gilt über Mitternacht. Speichern aktiviert den Zeitfenstermodus am echten Controller.",
    outlet: "Steckdose", confirmOutlet: "Diese echte Steckdose umschalten?", loading: "Bedienelemente werden geladen…",
    controlsFailed: "Bedienelemente konnten nicht geladen werden. Lade die Seite neu.",
  },
};

export function language(value = "en") {
  return String(value).toLowerCase().startsWith("de") ? "de" : "en";
}
export function text(locale, key) {
  return STRINGS[language(locale)][key] ?? STRINGS.en[key] ?? key;
}
export function validWindow(start, end, brightness) {
  const validTime = value => /^([01]\d|2[0-3]):[0-5]\d(:[0-5]\d)?$/.test(value || "");
  const normalized = value => value?.length === 5 ? value + ":00" : value;
  const value = Number(brightness);
  return validTime(start) && validTime(end) && normalized(start) !== normalized(end) && brightness !== "" && Number.isInteger(value) && value >= 1 && value <= 100;
}
