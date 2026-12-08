#ifndef SERIALUTILS_H
#define SERIALUTILS_H

#include <Arduino.h>
#include <esp_system.h>
#include <utility>

// Kurzaufrufe fuer Serial.print/println und eine einheitliche Startausgabe.
// Version: 1.1.0

// Mit -DSERIAL_UTILS_ENABLED=0 in build_flags werden p() und pl() zu leeren Funktionen,
// damit Ausgaben im Loop das Timing nicht stoeren (Serial.print blockiert, wenn der
// Sendepuffer voll ist). Die Startausgabe in serial_utils:: bleibt davon unberuehrt.
// Achtung: Die Argumente werden trotzdem ausgewertet, p(teureFunktion()) ruft die Funktion also auf.
#ifndef SERIAL_UTILS_ENABLED
#define SERIAL_UTILS_ENABLED 1
#endif

// Reicht alle Argumente an Serial.print durch: p("Drehzahl: "), p(rpm), p(winkel, 2), p(wert, HEX)
template <typename... Args>
inline void p(Args&&... args) {
#if SERIAL_UTILS_ENABLED
  Serial.print(std::forward<Args>(args)...);
#else
  ((void)args, ...);
#endif
}

// Wie p(), aber mit Zeilenumbruch. pl() ohne Argument gibt nur den Umbruch aus.
template <typename... Args>
inline void pl(Args&&... args) {
#if SERIAL_UTILS_ENABLED
  Serial.println(std::forward<Args>(args)...);
#else
  ((void)args, ...);
#endif
}

namespace serial_utils {

inline const char* resetReasonText(esp_reset_reason_t reason) {
  switch (reason) {
    case ESP_RST_POWERON:   return "Power-on / EN-Taste";
    case ESP_RST_EXT:       return "externer Pin";
    case ESP_RST_SW:        return "Software (esp_restart)";
    case ESP_RST_PANIC:     return "PANIC - Absturz/Exception";
    case ESP_RST_INT_WDT:   return "Interrupt-Watchdog";
    case ESP_RST_TASK_WDT:  return "Task-Watchdog";
    case ESP_RST_WDT:       return "anderer Watchdog";
    case ESP_RST_DEEPSLEEP: return "Aufwachen aus Deep Sleep";
    case ESP_RST_BROWNOUT:  return "BROWNOUT - Spannungseinbruch";
    case ESP_RST_SDIO:      return "SDIO";
    default:                return "unbekannt";
  }
}

// Programmname, optional Version, Build-Zeitpunkt und Grund des letzten Resets.
// __DATE__/__TIME__ stammen vom Kompilieren der Datei, die printHeader aufruft - also nur aus
// main.cpp aufrufen. Der Zeitpunkt aendert sich, wenn main.cpp neu kompiliert wird (main.cpp oder
// ein eingebundener Header geaendert), nicht bei Aenderungen an einer anderen .cpp.
inline void printHeader(const char* progName, const char* version = nullptr) {
  Serial.println();  // Abstand zur Bootloader-Ausgabe
  Serial.printf("Program: %s\n", progName);
  if (version != nullptr) {
    Serial.printf("Version: %s\n", version);
  }
  Serial.printf("Build:   %s %s\n", __DATE__, __TIME__);
  const esp_reset_reason_t reason = esp_reset_reason();
  Serial.printf("Reset:   %s (%d)\n", resetReasonText(reason), static_cast<int>(reason));
}

inline void printSetupStart() {
  Serial.println("\nSetup - Start\n");
}

// millis() am Ende von setup() ist die Zeit seit dem Start, also ungefaehr die Setup-Dauer.
inline void printSetupEnd() {
  Serial.printf("\nSetup - End (%lu ms)\n\n", millis());
}

}  // namespace serial_utils

#endif  // SERIALUTILS_H
