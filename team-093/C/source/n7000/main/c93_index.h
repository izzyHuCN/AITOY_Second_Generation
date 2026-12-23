#pragma once
/* 093-C answer-pack index: portable parsing, bounds and lookup.
   No IDF dependency, so the same code is compiled by the board image and by the
   host verification harness. File access and SHA-256 are supplied by the caller. */
#include <stdint.h>
#include <stddef.h>

#define C93_IDX_MAGIC "AI093IDX"
#define C93_PACK_MAGIC "AI093PCM"
#define C93_IDX_HEADER 512u
#define C93_IDX_ENTRY 48u
#define C93_IDX_VERSION 1u
#define C93_MAX_SAMPLES 240000u

typedef struct {
    uint32_t slot, offset, samples, peak;
    uint8_t sha[32];
} c93_entry;

typedef struct {
    uint32_t version, entries, pack_bytes, pack_slots;
    uint8_t pack_header_sha[32];
    uint8_t body_sha[32];
} c93_idx_header;

static inline uint32_t c93_u32(const uint8_t *p){
    return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);
}

/* 0 on success, negative on refusal. */
static inline int c93_idx_parse_header(const uint8_t *h,c93_idx_header *out){
    if(!h||!out)return -1;
    for(int i=0;i<8;i++)if(h[i]!=(uint8_t)C93_IDX_MAGIC[i])return -2;
    out->version=c93_u32(h+8);
    out->entries=c93_u32(h+12);
    out->pack_bytes=c93_u32(h+16);
    out->pack_slots=c93_u32(h+20);
    for(int i=0;i<32;i++){out->pack_header_sha[i]=h[24+i];out->body_sha[i]=h[56+i];}
    for(int i=88;i<(int)C93_IDX_HEADER;i++)if(h[i])return -3;
    if(out->version!=C93_IDX_VERSION)return -4;
    if(out->entries==0||out->entries>100000u)return -5;
    if(out->pack_bytes<=C93_IDX_HEADER)return -6;
    return 0;
}

static inline int c93_idx_parse_entry(const uint8_t *raw,c93_entry *e){
    if(!raw||!e)return -1;
    e->slot=c93_u32(raw);
    e->offset=c93_u32(raw+4);
    e->samples=c93_u32(raw+8);
    e->peak=c93_u32(raw+12);
    for(int i=0;i<32;i++)e->sha[i]=raw[16+i];
    return 0;
}

/* 64-bit arithmetic on purpose: offset+samples*2 must never wrap. */
static inline int c93_entry_check(const c93_entry *e,uint64_t pack_bytes){
    if(!e)return -1;
    if(e->slot==0)return -2;
    if(e->offset<C93_IDX_HEADER||(e->offset%512u))return -3;
    if(e->samples==0||e->samples>C93_MAX_SAMPLES)return -4;
    if((uint64_t)e->offset+(uint64_t)e->samples*2u>pack_bytes)return -5;
    return 0;
}

/* Entries are stored in strictly increasing slot order. */
static inline int c93_find_slot(const c93_entry *list,uint32_t n,uint32_t slot){
    uint32_t lo=0,hi=n;
    while(lo<hi){
        uint32_t mid=lo+(hi-lo)/2;
        if(list[mid].slot==slot)return (int)mid;
        if(list[mid].slot<slot)lo=mid+1;else hi=mid;
    }
    return -1;
}

static inline int c93_pack_header_check(const uint8_t *h,uint64_t file_bytes,uint32_t want_slots){
    if(!h)return -1;
    for(int i=0;i<8;i++)if(h[i]!=(uint8_t)C93_PACK_MAGIC[i])return -2;
    if(c93_u32(h+8)!=want_slots)return -3;
    if(c93_u32(h+12)!=24000u)return -4;
    if((uint64_t)c93_u32(h+16)!=file_bytes)return -5;
    for(int i=84;i<(int)C93_IDX_HEADER;i++)if(h[i])return -6;
    return 0;
}
