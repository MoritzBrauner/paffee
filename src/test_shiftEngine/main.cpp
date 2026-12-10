#include <ESP32Servo.h>
#include <Arduino.h>
#include <ShiftEnginge.h>
#include "pins.h"
#include <serialUtils.h>
#include <math.h>

constexpr const char* PROGRAM_NAME = "Shiftengine Test";
constexpr const char* PROGRAM_VERSION = "1.0.0";

//Plan: 
//Getriebe fertig bauen 
//Ein echtes Drivetrain-Objekt basteln und das Komplettgetriebe durchtesten 
//Poti an irgendeinen Pin als Input

namespace L = pins::drivetrain::left;
namespace R = pins::drivetrain::right;

Transmission leftTrans(L::MOTOR_PWM, L::MOTOR_DIRECTION, ledc::MOTOR_LEFT, L::PHOTOSENSOR, L::HALLSENSOR_1, L::HALLSENSOR_2);
Transmission rightTrans(R::MOTOR_PWM, R::MOTOR_DIRECTION, ledc::MOTOR_RIGHT, R::PHOTOSENSOR, R::HALLSENSOR_1, R::HALLSENSOR_2);
Drivetrain drivetrain(leftTrans, rightTrans, pins::drivetrain::SHIFT_SERVO);

//Pin 36, eigentlich Akkuspannung, aber für den Test i.O. 
constexpr uint8_t PIN_POTI = 36; 

uint16_t getPotiValue();

void setup() {
    Serial.begin(115200); 
    serial_utils::printHeader(PROGRAM_NAME, PROGRAM_VERSION);
    serial_utils::printSetupStart();

    drivetrain.init(); 
    drivetrain.calibrate(); 

    pinMode(PIN_POTI, INPUT); 

    serial_utils::printSetupEnd();

    while (getPotiValue() >= 563) { 
      Serial.println("Plz set poti to 0.");  
      delay(1000);
    }
}

uint16_t getPotiValue() {
    uint16_t poti_input = analogRead(PIN_POTI); 
    return map(poti_input, 0, 4096, 512, 1023); 
}

void loop() { 
    static Timer printTimer(200); 
    uint16_t potiValue = getPotiValue(); 
    drivetrain.update(512, potiValue); 
    if (printTimer.fires()) {
      const RotationSpeeds l = leftTrans.getRotationalSpeeds();
      const RotationSpeeds r = rightTrans.getRotationalSpeeds();
      Serial.printf("Poti: %4u    Links Motor: %6.0f  Abtrieb: %5.0f    Rechts Motor: %6.0f  Abtrieb: %5.0f rpm\n",           
        potiValue, l.input, l.output, r.input, r.output);
    }
}