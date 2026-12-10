#include <Arduino.h>
#include <ESP32Servo.h>
#include "pins.h"
#include <ShiftEnginge.h>
#include "serialUtils.h"

// Testprogramm: faehrt den Schaltservo (DS3218, 270-Grad-Version) langsam
// zwischen den Gang-Endlagen der Firmware hin und her.
//
//   pio run -e test_servo -t upload -t monitor
//
// Endlagen, Pin und Ansteuerung kommen aus ShiftEnginge.h bzw. pins.h, damit
// der Test genau das faehrt, was die Firmware beim Schalten faehrt:
// 1. Gang SERVO_FIRST_US, Neutral SERVO_MIDDLE_US, 2. Gang SERVO_SECOND_US
// (+-45 Grad, 16 Bit).
//
// VORSICHT beim +-45-Grad-Gestaenge: Es gibt keinen Totpunkt mehr. Faehrt der
// Servo ueber die Gang-Endlage hinaus, drueckt er die Muffe mit voller Kraft
// gegen den Anschlag (brummt, zieht Dauerstrom, zerlegt gedruckte Teile).
// Deshalb hier NICHT einfach den Bereich aufziehen. Zum Ausmessen der echten
// Endlagen PULSE_EXTRA_US in kleinen Schritten (5-10 us = 0,7-1,4 Grad)
// erhoehen und zuhoeren bzw. Strom beobachten. Sobald der Servo in der Endlage
// brummt, ist der Anschlag erreicht -> zurueck und die Endlage in ShiftEnginge.h
// (SERVO_FIRST_US / SERVO_SECOND_US) entsprechend eintragen.

constexpr int PULSE_EXTRA_US = 0;  // zusaetzlich ueber die Firmware-Endlagen hinaus

constexpr int PULSE_MIN_US = SERVO_FIRST_US - PULSE_EXTRA_US;
constexpr int PULSE_MAX_US = SERVO_SECOND_US + PULSE_EXTRA_US;

constexpr int STEP_US       = 5;    // Schrittweite pro Update
constexpr int STEP_DELAY_MS = 20;   // Tempo: kleiner = schneller
constexpr int HOLD_MS       = 2000;  // Pause an den Endlagen

Servo servo;

// Faehrt den Servo in kleinen Schritten von fromUs nach toUs.
// Ohne diese Rampe wuerde er mit voller Geschwindigkeit springen.
void sweepTo(int fromUs, int toUs) {
  const int step = (toUs >= fromUs) ? STEP_US : -STEP_US;

  for (int us = fromUs; (step > 0) ? (us <= toUs) : (us >= toUs); us += step) {
    servo.writeMicroseconds(us);

    if (us % 100 == 0) {
      Serial.printf("  %4d us\n", us);
    }
    delay(STEP_DELAY_MS);
  }

  servo.writeMicroseconds(toUs);  // exakte Endlage, falls STEP_US nicht aufgeht
}

void setup() {
  Serial.begin(115200);
  delay(300);

  serial_utils::printHeader("Servo-Test Schaltservo DS3218");
  Serial.printf("Pin: GPIO%d   Bereich: %d..%d us (Neutral %d us)\n",
                pins::drivetrain::SHIFT_SERVO, PULSE_MIN_US, PULSE_MAX_US, SERVO_MIDDLE_US);

  // Gleiche Ansteuerung wie Drivetrain::init(): LEDC-Timer 0, 50 Hz, 16 Bit.
  // setTimerWidth(16) muss NACH attach() kommen (attach() setzt auf 10 Bit
  // zurueck) und direkt danach writeMicroseconds().
  ESP32PWM::allocateTimer(0);
  servo.setPeriodHertz(50);

  // Bewusst weiter aufgezogen als der Sweep-Bereich: attach() begrenzt
  // writeMicroseconds() hart. So kannst du oben PULSE_EXTRA_US aendern,
  // ohne hier nachziehen zu muessen.
  servo.attach(pins::drivetrain::SHIFT_SERVO, 500, 2500);
  servo.setTimerWidth(16);

  Serial.println("Fahre auf Mittelstellung...");
  servo.writeMicroseconds(SERVO_MIDDLE_US);
  delay(1000);

  Serial.println("Start.");
}

void loop() {
  Serial.println("Fahre in den 2. Gang..");
  sweepTo(SERVO_MIDDLE_US, PULSE_MAX_US);
  delay(HOLD_MS);

  Serial.println("Fahre in den 1. Gang..");
  sweepTo(PULSE_MAX_US, PULSE_MIN_US);
  delay(HOLD_MS);

  Serial.println("In Mittelstellung..");
  sweepTo(PULSE_MIN_US, SERVO_MIDDLE_US);
  delay(HOLD_MS);
}
