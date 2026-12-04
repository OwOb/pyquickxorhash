// QuickXorHash core, independent of Python.
// A C port of Microsoft's C# reference implementation.

#ifndef PYQUICKXORHASH_H
#define PYQUICKXORHASH_H

#include <stdint.h>
#include <stddef.h>

#define QXH_BITS_PER_BYTE       8
#define QXH_NUM_FULL_BYTE(x)    ((x) / QXH_BITS_PER_BYTE)
#define QXH_BYTE_TAIL_BITS(x)   ((x) % QXH_BITS_PER_BYTE)

// The state is stored in 64-bit cells.
#define QXH_BITS_PER_CELL       64
#define QXH_BYTES_PER_CELL      ((QXH_BITS_PER_CELL) / (QXH_BITS_PER_BYTE))
#define QXH_NUM_FULL_CELL(x)    ((x) / QXH_BITS_PER_CELL)
#define QXH_CELL_TAIL_BITS(x)   ((x) % QXH_BITS_PER_CELL)

#define QXH_WIDTH               160                                 // size of the hash in bits
#define QXH_SHIFT               11                                  // bits to advance per input byte
#define QXH_HASH_LEN            QXH_NUM_FULL_BYTE(QXH_WIDTH)        // discard last bits if less than 1 byte
#define QXH_CELL_REMAINDER      QXH_CELL_TAIL_BITS(QXH_WIDTH)       // bits used in the last cell
// Number of cells needed to hold QXH_WIDTH bits.
#define QXH_CELL_LEN            (QXH_NUM_FULL_CELL(QXH_WIDTH) + (QXH_CELL_REMAINDER ? 1 : 0))


typedef struct qxh {
    size_t   shifted;               // bit position in the state for the next input byte
    uint64_t len;                   // total number of bytes hashed so far
    uint64_t cell[QXH_CELL_LEN];    // the state; the last cell is only partly used
} qxh;


void qxh_init(qxh *);
// May be called repeatedly; how the input is split does not change the result.
void qxh_update(qxh *, const uint8_t *, const size_t);
// Does not modify the state, so hashing can continue afterwards.
void qxh_final(const qxh *, uint8_t[QXH_HASH_LEN]);


#endif  // PYQUICKXORHASH_H
