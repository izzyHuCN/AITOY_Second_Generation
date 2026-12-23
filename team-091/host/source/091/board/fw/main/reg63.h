#pragma once
#include <stdint.h>
template<class Ctrl> int set_adc63(const Ctrl* ctrl,int* r16,int* r14){
    if(!ctrl||!ctrl->read_reg||!ctrl->write_reg)return -17;
    uint8_t gain=5,adc=0,mode=0;
    if(ctrl->write_reg(ctrl,0x16,1,&gain,1)!=0)return -14;
    if(ctrl->read_reg(ctrl,0x16,1,&adc,1)!=0)return -15;
    if(r16)*r16=int(adc);
    if(ctrl->read_reg(ctrl,0x14,1,&mode,1)!=0)return -16;
    if(r14)*r14=int(mode);
    return adc!=5?-18:(mode&0x40)?-19:0;
}
