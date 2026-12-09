/*
 * This file is part of the MicroPython project, http://micropython.org/
 *
 * The MIT License (MIT)
 *
 * Copyright (c) 2013, 2014 Damien P. George and 2017, 2018 Rami Ali
 *
 * Permission is hereby granted, free of charge, to any person obtaining a copy
 * of this software and associated documentation files (the "Software"), to deal
 * in the Software without restriction, including without limitation the rights
 * to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
 * copies of the Software, and to permit persons to whom the Software is
 * furnished to do so, subject to the following conditions:
 *
 * The above copyright notice and this permission notice shall be included in
 * all copies or substantial portions of the Software.
 *
 * THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
 * IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
 * FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
 * AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
 * LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
 * OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
 * THE SOFTWARE.
 */

#include <unistd.h>
#include "py/mphal.h"
#include "library.h"
#if defined(PE_HOST_INSTRUMENT) || defined(PE_WASM_HEADLESS)
#include <emscripten.h>
#endif
#ifdef PE_HOST_INSTRUMENT
#include "pe_host.h"
#endif

static void stderr_print_strn(void *env, const char *str, size_t len) {
    (void)env;
    write(2, str, len);
}

const mp_print_t mp_stderr_print = {NULL, stderr_print_strn};

mp_uint_t mp_hal_stdout_tx_strn(const char *str, size_t len) {
    return write(1, str, len);
}

void mp_hal_delay_ms(mp_uint_t ms) {
#ifdef PE_HOST_INSTRUMENT
    if(pe_virtual()) {pe_delay_us((uint64_t)ms*1000);return;}
#endif
    uint32_t start = mp_hal_ticks_ms();
    while (mp_hal_ticks_ms() - start < ms) {
    }
}

void mp_hal_delay_us(mp_uint_t us) {
#ifdef PE_HOST_INSTRUMENT
    if(pe_virtual()) {pe_delay_us(us);return;}
#endif
    uint32_t start = mp_hal_ticks_us();
    while (mp_hal_ticks_us() - start < us) {
    }
}

mp_uint_t mp_hal_ticks_us(void) {
#ifdef PE_HOST_INSTRUMENT
    if(pe_virtual()) {return pe_clock_us();}
#endif
    #if defined(PE_HOST_INSTRUMENT) || defined(PE_WASM_HEADLESS)
    return (mp_uint_t)(uint64_t)(emscripten_get_now()*1000.0);
    #else
    return mp_js_ticks_ms() * 1000;
    #endif
}

mp_uint_t mp_hal_ticks_ms(void) {
#ifdef PE_HOST_INSTRUMENT
    if(pe_virtual()) {return pe_clock_us()/1000;}
#endif
    return mp_js_ticks_ms();
}

mp_uint_t mp_hal_ticks_cpu(void) {
    return 0;
}

uint64_t mp_hal_time_ms(void) {
    double mm = mp_js_time_ms();
    return (uint64_t)mm;
}

uint64_t mp_hal_time_ns(void) {
    return mp_hal_time_ms() * 1000000ULL;
}

extern int mp_interrupt_char;

int mp_hal_get_interrupt_char(void) {
    return mp_interrupt_char;
}
