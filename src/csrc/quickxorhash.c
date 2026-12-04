#include <stdint.h>
#include <string.h>

#include "quickxorhash.h"


// Chunk size used by qxh_update: small enough to stay in the CPU cache while
// qxh_update_chunk scans it QXH_WIDTH times.
#define QXH_CHUNK ((size_t)QXH_WIDTH * 256)


void
qxh_init(qxh *q)
{
    memset(q, 0, sizeof(*q));
}


// Bytes that are QXH_WIDTH apart are XORed into the same bit position, so
// fold them together first and mix each of the QXH_WIDTH positions in once.
static void
qxh_update_chunk(qxh *q, const uint8_t *data, const size_t len)
{
    const size_t iterations = (len > QXH_WIDTH) ? QXH_WIDTH : len;
    size_t cell_index = QXH_NUM_FULL_CELL(q->shifted);
    size_t cell_bitpos = QXH_CELL_TAIL_BITS(q->shifted);

    for (size_t i = 0; i < iterations; ++i) {
        size_t next_cell = cell_index + 1;
        size_t cell_bits = QXH_BITS_PER_CELL;
        // The last cell holds only QXH_CELL_REMAINDER bits and wraps to cell 0.
        if (next_cell == QXH_CELL_LEN) {
            next_cell = 0;
#if QXH_CELL_REMAINDER > 0
            cell_bits = QXH_CELL_REMAINDER;
#endif  // QXH_CELL_REMAINDER > 0
        }

        // XOR of every input byte that belongs at this position.
        uint8_t new_byte = 0x0;
        for (size_t j = i; j < len; j += QXH_WIDTH) {
            new_byte ^= data[j];
        }

        // A byte that crosses the end of the cell puts its high bits in the
        // next one. In the last cell the first line also sets bits above
        // QXH_CELL_REMAINDER; those are never read.
        q->cell[cell_index] ^= (uint64_t)new_byte << cell_bitpos;
        if (cell_bitpos + QXH_BITS_PER_BYTE > cell_bits) {
            q->cell[next_cell] ^= (uint64_t)new_byte >> (cell_bits - cell_bitpos);
        }

        cell_bitpos += QXH_SHIFT;
        if (cell_bitpos >= cell_bits) {
            cell_index = next_cell;
            cell_bitpos -= cell_bits;
        }
    }

    // Where the next call starts: QXH_SHIFT bits further for each byte consumed.
    q->shifted += QXH_SHIFT * (len % QXH_WIDTH);
    q->shifted %= QXH_WIDTH;
    q->len += len;
}


void qxh_update(qxh *q, const uint8_t *data, size_t len) {
    while (len > QXH_CHUNK) {
        qxh_update_chunk(q, data, QXH_CHUNK);
        data += QXH_CHUNK;
        len -= QXH_CHUNK;
    }
    qxh_update_chunk(q, data, len);
}


void
qxh_final(const qxh *q, uint8_t out[QXH_HASH_LEN])
{
    // The state as little-endian bytes, whatever the host byte order.
    for (size_t i = 0; i < QXH_HASH_LEN; ++i) {
        out[i] = (uint8_t)(q->cell[i / QXH_BYTES_PER_CELL] >> (QXH_BITS_PER_BYTE * (i % QXH_BYTES_PER_CELL)));
    }
    // XOR the total length into the last 8 bytes, as a little-endian integer.
    for (size_t i = 0; i < sizeof(q->len); ++i) {
        out[QXH_HASH_LEN - sizeof(q->len) + i] ^= (uint8_t)(q->len >> (QXH_BITS_PER_BYTE * i));
    }
}
