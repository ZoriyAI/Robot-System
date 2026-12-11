#include <stddef.h>
#include <stdint.h>

#include "user_abi.h"

static uint64_t call(uint64_t operation, uint64_t first, uint64_t second)
{
    __asm__ volatile("int %1"
                     : "+a"(operation) : "i"(USER_SYSCALL_VECTOR), "D"(first), "S"(second)
                     : "cc", "memory");
    return operation;
}

static void write_text(const char *text)
{
    size_t length = 0;
    while (text[length] != '\0') {
        ++length;
    }
    call(USER_SYS_WRITE, (uintptr_t)text, length);
}

static void write_number(uint64_t value)
{
    char buffer[21];
    char *digit = buffer + sizeof(buffer) - 1;
    *digit = '\0';
    do {
        *--digit = (char)('0' + value % 10);
        value /= 10;
    } while (value != 0);
    write_text(digit);
}

static int starts_with(const char *text, const char *prefix)
{
    while (*prefix != '\0') {
        if (*text++ != *prefix++) {
            return 0;
        }
    }
    return 1;
}

enum { task_added = 1, task_done, memory_note, session_checkpoint, checklist_revision, text_limit = 119 };
struct record {
    unsigned char magic[8];
    uint32_t sequence, checksum;
    uint16_t length;
    uint8_t kind, reserved;
    char text[492];
};
_Static_assert(sizeof(struct record) == 512, "record occupies one disk sector");

struct journal {
    uint32_t count, checkpoint, revision, capacity;
    uint8_t tasks[ROBOT_JOURNAL_MAX_SECTORS];
    int healthy, mirrored;
};

static const unsigned char legacy_magic[] = "RBTLOG01";
static const unsigned char current_magic[] = "RBTLOG02";

static int same_bytes(const void *left, const void *right, size_t length)
{
    const unsigned char *a = left;
    const unsigned char *b = right;
    for (size_t i = 0; i < length; ++i) {
        if (a[i] != b[i]) {
            return 0;
        }
    }
    return 1;
}

static uint32_t checksum(struct record *record)
{
    uint32_t saved = record->checksum;
    record->checksum = 0;
    uint32_t hash = UINT32_C(2166136261);
    const unsigned char *bytes = (const unsigned char *)record;
    for (size_t i = 0; i < sizeof(*record); ++i) {
        hash = (hash ^ bytes[i]) * UINT32_C(16777619);
    }
    record->checksum = saved;
    return hash;
}

enum record_status { invalid = -2, torn = -1, blank = 0, valid = 1, interrupted = 2 };

static int classify_record(uint32_t sequence, const unsigned char *magic, struct record *record)
{
    const unsigned char *bytes = (const unsigned char *)record;
    size_t pos = 0;
    while (pos < sizeof(*record) && bytes[pos] == 0) {
        ++pos;
    }
    if (pos == sizeof(*record)) {
        return blank;
    }
    if (record->checksum != checksum(record)) {
        return torn;
    }
    if (!same_bytes(record->magic, magic, sizeof(record->magic))
        || record->sequence != sequence || record->reserved != 0
        || record->kind < task_added || record->kind > checklist_revision
        || record->length == 0 || record->length > text_limit
        || record->text[record->length] != '\0') {
        return invalid;
    }
    for (pos = 0; pos < record->length; ++pos) {
        unsigned char byte = (unsigned char)record->text[pos];
        if (byte < ' ' || byte == 127) {
            return invalid;
        }
    }
    return valid;
}

static int read_record_copy(uint32_t sector, uint32_t sequence, const unsigned char *magic,
                            struct record *record)
{
    if (call(USER_SYS_BLOCK_READ, sector, (uintptr_t)record) != 0) {
        return invalid;
    }
    return classify_record(sequence, magic, record);
}

static int read_record(const struct journal *journal, uint32_t index, struct record *record)
{
    if (!journal->mirrored) {
        return read_record_copy(index, index + 1, legacy_magic, record);
    }
    uint32_t sector = 1 + 2 * index;
    struct record copies[2];
    int first, second;
    if (call(USER_SYS_BLOCK_READ_PAIR, sector, (uintptr_t)copies) == 0) {
        first = classify_record(index + 1, current_magic, &copies[0]);
        second = classify_record(index + 1, current_magic, &copies[1]);
    } else {
        first = read_record_copy(sector, index + 1, current_magic, &copies[0]);
        second = read_record_copy(sector + 1, index + 1, current_magic, &copies[1]);
    }
    if (first == invalid || second == invalid) {
        return invalid;
    }
    if (first == valid) {
        if (second == valid && !same_bytes(&copies[0], &copies[1], sizeof(*record))) {
            return invalid;
        }
        *record = copies[0];
        return valid;
    }
    if (second == valid) {
        *record = copies[1];
        return valid;
    }
    if (second == blank) {
        return first == torn ? interrupted : blank;
    }
    return invalid;
}

static int journal_header_ok(void)
{
    struct record header;
    if (call(USER_SYS_BLOCK_READ, 0, (uintptr_t)&header) != 0
        || !same_bytes(header.magic, current_magic, sizeof(header.magic))) {
        return 0;
    }
    const unsigned char *bytes = (const unsigned char *)&header;
    for (size_t i = sizeof(header.magic); i < sizeof(header); ++i) {
        if (bytes[i] != 0) {
            return 0;
        }
    }
    return 1;
}

static uint32_t task_id(const char *text)
{
    uint32_t id = 0;
    for (; *text != '\0'; ++text) {
        if (*text < '0' || *text > '9') {
            return 0;
        }
        id = id * 10 + (uint32_t)(*text - '0');
        if (id > ROBOT_JOURNAL_MAX_SECTORS) {
            return 0;
        }
    }
    return id;
}

static int record_applies(const struct journal *journal, const struct record *record)
{
    if (record->kind != task_done) {
        return 1;
    }
    uint32_t id = task_id(record->text);
    return id != 0 && id <= journal->count && journal->tasks[id - 1] == 1;
}

static void apply_record(struct journal *journal, const struct record *record)
{
    if (record->kind == task_added) {
        journal->tasks[journal->count] = 1;
    } else if (record->kind == task_done) {
        journal->tasks[task_id(record->text) - 1] = 2;
    } else if (record->kind == session_checkpoint) {
        journal->checkpoint = record->sequence;
    } else if (record->kind == checklist_revision) {
        journal->revision = record->sequence;
    }
    ++journal->count;
}

static void replay(struct journal *journal)
{
    struct record record;
    int end_of_log = 0;
    int recovered = 0;
    if (journal->capacity == 0) {
        write_text("ROBOT_STATE_UNAVAILABLE\nRecovery: no state disk. Changes disabled.\n");
        return;
    }
    if (!journal->mirrored || journal_header_ok()) {
        for (uint32_t index = 0; index < journal->capacity; ++index) {
            int status = read_record(journal, index, &record);
            if (status == blank || (status == interrupted && !end_of_log)) {
                end_of_log = 1;
                recovered |= status == interrupted;
                continue;
            }
            if (status != valid || end_of_log || !record_applies(journal, &record)) {
                write_text("ROBOT_STATE_UNAVAILABLE\nRecovery: journal unreadable. Changes disabled.\n");
                return;
            }
            apply_record(journal, &record);
        }
        journal->healthy = 1;
        if (recovered) {
            write_text("ROBOT_STATE_TAIL_RECOVERED\nRecovery: interrupted append skipped.\n");
        }
        write_text("ROBOT_CHECKLIST_READY\n");
    } else {
        write_text("ROBOT_STATE_UNAVAILABLE\nRecovery: journal header unreadable. Changes disabled.\n");
    }
}

static void show_records(struct journal *journal, uint8_t kind, int pending_only)
{
    if (!journal->healthy) {
        write_text("state unavailable\n");
        return;
    }
    if (kind == session_checkpoint && journal->checkpoint == 0) {
        write_text("resume: no saved session\n");
        return;
    }
    uint32_t first = kind == session_checkpoint ? journal->checkpoint - 1 : 0;
    uint32_t last = kind == session_checkpoint ? journal->checkpoint : journal->count;
    int shown = 0;
    for (uint32_t sector = first; sector < last; ++sector) {
        if (pending_only && journal->tasks[sector] != 1) {
            continue;
        }
        struct record record;
        if (read_record(journal, sector, &record) != valid || (pending_only && record.kind != task_added)) {
            journal->healthy = 0;
            write_text("state unavailable\n");
            return;
        }
        if (record.kind == kind) {
            shown = 1;
            if (kind == task_added) {
                write_text(journal->tasks[sector] == 2 ? "[x] #" : "[ ] #");
                write_number(record.sequence);
                write_text(" ");
            } else {
                write_text(kind == memory_note ? "memory: " : "resume: ");
            }
            write_text(record.text);
            write_text("\n");
        }
    }
    if (pending_only && !shown) {
        write_text("No pending checklist items.\n");
    }
}

static int persist_record(uint32_t sector, struct record *record)
{
    return call(USER_SYS_BLOCK_WRITE, sector, (uintptr_t)record) == 0
           && call(USER_SYS_BLOCK_FLUSH, 0, 0) == 0;
}

static void save_record(struct journal *journal, uint8_t kind, const char *text)
{
    if (!journal->healthy || journal->count >= journal->capacity) {
        write_text(journal->healthy ? "state disk full\n" : "state unavailable\n");
        return;
    }
    struct record record;
    for (size_t i = 0; i < sizeof(record); ++i) {
        ((unsigned char *)&record)[i] = 0;
    }
    const unsigned char *magic = journal->mirrored ? current_magic : legacy_magic;
    for (size_t i = 0; i < sizeof(record.magic); ++i) {
        record.magic[i] = magic[i];
    }
    record.sequence = journal->count + 1;
    record.kind = kind;
    while (text[record.length] != '\0' && record.length < text_limit) {
        record.text[record.length] = text[record.length];
        ++record.length;
    }
    if (record.length == 0) {
        write_text("text required\n");
        return;
    }
    if (!record_applies(journal, &record)) {
        uint32_t id = task_id(text);
        write_text(id != 0 && journal->tasks[id - 1] == 2 ? "already done\n" : "unknown task\n");
        return;
    }
    record.checksum = checksum(&record);
    uint32_t sector = journal->mirrored ? 1 + 2 * journal->count : journal->count;
    if (!persist_record(sector, &record)
        || (journal->mirrored && !persist_record(sector + 1, &record))) {
        journal->healthy = 0;
        write_text("save uncertain; restart to check disk\n");
        return;
    }
    apply_record(journal, &record);
    write_text("saved #");
    write_number(record.sequence);
    write_text("\n");
}

static void show_checklist_progress(const struct journal *journal)
{
    uint32_t total = 0;
    uint32_t done = 0;
    for (uint32_t index = 0; index < journal->count; ++index) {
        total += journal->tasks[index] != 0;
        done += journal->tasks[index] == 2;
    }
    write_text("checklist-progress ");
    write_number(done);
    write_text("/");
    write_number(total);
    write_text("\n");
}

static void execute(struct journal *journal, const char *line)
{
    if (*line == '\0') {
        return;
    }
    if (starts_with(line, "help") && line[4] == '\0') {
        write_text("commands: help, echo TEXT, ticks, probe, exit\n");
        write_text("checklist, task-add TEXT, done ID, remember TEXT, memory, checkpoint TEXT, resume\n");
        write_text("checklist pending: show unfinished items by their original IDs\n");
        write_text("status: show the saved workspace and journal capacity\n");
    } else if (starts_with(line, "status") && line[6] == '\0') {
        write_text("ROBOT_WORKSPACE_BEGIN\n");
        write_text("journal ");
        write_number(journal->count);
        write_text("/");
        write_number(journal->capacity);
        write_text(journal->healthy ? " ready\n" : " unavailable\n");
        show_records(journal, task_added, 0);
        show_records(journal, memory_note, 0);
        show_records(journal, session_checkpoint, 0);
        if (journal->healthy && journal->revision != 0) {
            struct record version;
            if (read_record(journal, journal->revision - 1, &version) == valid) {
                write_text("checklist-version: ");
                write_text(version.text);
                write_text("\n");
            }
        }
        if (journal->healthy) {
            show_checklist_progress(journal);
        }
        write_text("ROBOT_WORKSPACE_END\n");
    } else if (starts_with(line, "checklist") && line[9] == '\0') {
        show_records(journal, task_added, 0);
    } else if (starts_with(line, "checklist pending") && line[17] == '\0') {
        show_records(journal, task_added, 1);
    } else if (starts_with(line, "task-add ")) {
        save_record(journal, task_added, line + 9);
    } else if (starts_with(line, "done ")) {
        save_record(journal, task_done, line + 5);
    } else if (starts_with(line, "remember ")) {
        save_record(journal, memory_note, line + 9);
    } else if (starts_with(line, "memory") && line[6] == '\0') {
        show_records(journal, memory_note, 0);
    } else if (starts_with(line, "checkpoint ")) {
        save_record(journal, session_checkpoint, line + 11);
    } else if (starts_with(line, "resume") && line[6] == '\0') {
        show_records(journal, session_checkpoint, 0);
    } else if (starts_with(line, "echo ")) {
        write_text("echo: ");
        write_text(line + 5);
        write_text("\n");
    } else if (starts_with(line, "ticks") && line[5] == '\0') {
        write_text("ticks: ");
        write_number(call(USER_SYS_TICKS, 0, 0));
        write_text("\n");
#ifdef ROBOT_TEST_USER_FAULT
    } else if (starts_with(line, "selftest-trap") && line[13] == '\0') {
        __asm__ volatile("ud2");
#endif
    } else if (starts_with(line, "probe") && line[5] == '\0') {
        uint64_t result = call(USER_SYS_WRITE, 0x100000, 1);
        write_text(result == UINT64_MAX ? "probe: denied\n" : "probe: failed\n");
    } else if (starts_with(line, "exit") && line[4] == '\0') {
        write_text("bye\n");
        call(USER_SYS_EXIT, 0, 0);
    } else {
        write_text("unknown command\n");
    }
}

__attribute__((section(".text.start"))) _Noreturn void console_main(void)
{
    char line[120];
    struct journal journal;
    journal.count = journal.checkpoint = journal.revision = 0;
    journal.healthy = 0;
    uint64_t capacity = call(USER_SYS_BLOCK_CAPACITY, 0, 0);
    journal.mirrored = capacity == ROBOT_JOURNAL_MIRRORED_SECTORS;
    journal.capacity = (uint32_t)(journal.mirrored ? ROBOT_JOURNAL_MAX_SECTORS : capacity);
    if (capacity != 128 && capacity != ROBOT_JOURNAL_MAX_SECTORS && !journal.mirrored) {
        journal.capacity = 0;
    }
    for (size_t i = 0; i < sizeof(journal.tasks); ++i) {
        journal.tasks[i] = 0;
    }
    size_t length = 0;
    int overflow = 0;
    replay(&journal);
    if (journal.healthy) {
        write_text("Startup checklist\n");
        show_records(&journal, task_added, 0);
        show_records(&journal, session_checkpoint, 0);
    }
    write_text("ROBOT_CONSOLE_READY\nrobot> ");
    for (;;) {
        unsigned char ch = (unsigned char)call(USER_SYS_READ, 0, 0);
        if (ch == '\r' || ch == '\n') {
            write_text("\n");
            line[length] = '\0';
            if (overflow) {
                write_text("line too long\n");
            } else {
                execute(&journal, line);
            }
            length = 0;
            overflow = 0;
            write_text("robot> ");
        } else if ((ch == '\b' || ch == 127) && length != 0 && !overflow) {
            do {
                --length;
            } while (length != 0 && ((unsigned char)line[length] & 0xc0) == 0x80);
            write_text("\b \b");
        } else if (ch >= ' ' && ch != 127) {
            if (length + 1 < sizeof(line) && !overflow) {
                line[length++] = ch;
                call(USER_SYS_WRITE, (uintptr_t)&ch, 1);
            } else {
                overflow = 1;
            }
        }
    }
}
