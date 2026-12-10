#ifndef PAFFEE_PINS_H
#define PAFFEE_PINS_H

#include <stdint.h>

//Belegung laut doku/08-esp32-pinbelegung.md. Bei Aenderungen beides anpassen.

namespace pins {
    constexpr uint8_t BATTERY_VOLTAGE = 36;   //ADC1, geht auch mit WLAN
    namespace drivetrain {
        constexpr uint8_t SHIFT_SERVO = 13;
        namespace left {
            constexpr uint8_t MOTOR_PWM = 33;
            constexpr uint8_t MOTOR_DIRECTION = 32;
            constexpr uint8_t PHOTOSENSOR = 35;   //nur Eingang, Pull-up muss auf dem Modul sitzen
            constexpr uint8_t HALLSENSOR_1 = 39;  //nur Eingang, Pull-up muss auf dem Modul sitzen
            constexpr uint8_t HALLSENSOR_2 = 34;  //nur Eingang, Pull-up muss auf dem Modul sitzen
        } //namespace left
        namespace right {
            constexpr uint8_t MOTOR_PWM = 12;    //Strapping-Pin: 10k Pull-down Pflicht
            constexpr uint8_t MOTOR_DIRECTION = 14;
            constexpr uint8_t PHOTOSENSOR = 27;
            constexpr uint8_t HALLSENSOR_1 = 25;
            constexpr uint8_t HALLSENSOR_2 = 26;
        } //namespace right

    } //namespace drivetrain
    namespace turret {
        constexpr uint8_t ELEVATION_SERVO = 21;
        constexpr uint8_t ENN = 0;          //Strapping-Pin: erst HIGH schreiben, dann OUTPUT_OPEN_DRAIN
        constexpr uint8_t STEP = 2;
        constexpr uint8_t DIRECTION = 15;

        namespace bb {
            constexpr uint8_t SWITCH = 23;
            constexpr uint8_t GATE = 22;
        } //namespace bb

    } //namespace turret

    //SPI.begin(SCK, MISO, MOSI, CSN) vor radio.begin() aufrufen, sonst legt RF24 MOSI auf GPIO23 (BB-Schalter)
    namespace nrf24 {
        constexpr uint8_t MISO = 19;
        constexpr uint8_t SCK = 18;
        constexpr uint8_t CSN = 5;
        constexpr uint8_t MOSI = 17;
        constexpr uint8_t CE = 16;
        constexpr uint8_t IRQ = 4;             //Pegel lesen, kein Flanken-Interrupt
    } //namespace nrf24

} //namespace pins

//LEDC-Kanaele. Je zwei Kanaele teilen sich einen Timer (Timer = (Kanal / 2) % 4) und damit Frequenz und Aufloesung.
//Kanal 0/1: vergibt ESP32Servo selbst an die Servos (Timer 0, 50 Hz).
namespace ledc {
    constexpr uint8_t MOTOR_LEFT = 2;     //Timer 1, 20 kHz
    constexpr uint8_t MOTOR_RIGHT = 3;    //Timer 1
    constexpr uint8_t TURRET_STEP = 4;    //Timer 2, Kanal 5 frei lassen: gleicher Timer, Frequenz aendert sich mit
    constexpr uint8_t BB = 6;             //Timer 3
} //namespace ledc

#endif // PAFFEE_PINS_H
