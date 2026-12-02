#include "Timer.h"

Timer::Timer(unsigned long ms) {
    interval = ms * 1000UL;
    lastTick = micros();
}

bool Timer::fires() {
    unsigned long now = micros();
    if (now - lastTick >= interval) {
        lastTick = now;
        return true;  
    }
    return false; 
}

StagedTimer::StagedTimer(unsigned long ms, uint8_t stages): Timer(ms) {
    this->currentStage = 1; 
    this->stages = stages; 
}

uint8_t StagedTimer::getStage() {
    if (fires()) currentStage ++; 
    if (currentStage > stages) currentStage = 1; 
    return currentStage;  
}

SingleUseStagedTimer::SingleUseStagedTimer(unsigned long ms, uint8_t stages, bool enabled): StagedTimer(ms, stages) {
    this->enabled = enabled; 
    this->paused = false;
}

SingleUseStagedTimer::SingleUseStagedTimer(const unsigned long* stageIntervalsMs, uint8_t stages, bool enabled): StagedTimer(stageIntervalsMs[0], stages) {
    this->enabled = enabled;
    this->paused = false;
    this->stageIntervalsMs = stageIntervalsMs;
}

//Intervall auf die Dauer der aktuellen Stufe setzen (nur mit Stufen-Array)
void SingleUseStagedTimer::applyStageInterval() {
    if (stageIntervalsMs == nullptr) return;
    if (currentStage < 1 || currentStage > stages) return;
    this->interval = stageIntervalsMs[currentStage - 1] * 1000UL;
}

uint8_t SingleUseStagedTimer::getStage() {
    if (!isEnabled()) return 0;
    if (paused) return currentStage;  
    if (fires()) {
        currentStage ++;
        applyStageInterval();
    }
    if (currentStage > stages) {
        this->enabled = false; 
        this->currentStage = 1; 
        applyStageInterval();
        return 0; 
    }
    return currentStage; 
}

void SingleUseStagedTimer::reset(bool start) {
    this->lastTick = micros();
    this->paused = false;  
    this->currentStage = 1; 
    applyStageInterval();
    if (start) this->enabled = true; 
} 
        //void disable(); 
bool SingleUseStagedTimer::isEnabled() {
    return this->enabled;
} 


void SingleUseStagedTimer::pause() {
    this->paused = true;
}

void SingleUseStagedTimer::advance() {
    this->paused = false; 
    this->lastTick = micros(); 
    this->currentStage++; 
    applyStageInterval();
    //this->getStage(); 
}  
