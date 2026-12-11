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
    int healthy;
};

static const unsigned char record_magic[] = "RBTLOG01";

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

/* Return 1 for a valid record, 0 for an empty sector, -1 for unreadable data. */
static int read_record(uint32_t sector, struct record *record)
{
    if (call(USER_SYS_BLOCK_READ, sector, (uintptr_t)record) != 0) {
        return -1;
    }
    const unsigned char *bytes = (const unsigned char *)record;
    size_t pos = 0;
    while (pos < sizeof(*record) && bytes[pos] == 0) {
        ++pos;
    }
    if (pos == sizeof(*record)) {
        return 0;
    }
    for (pos = 0; pos < sizeof(record->magic); ++pos) {
        if (record->magic[pos] != record_magic[pos]) {
            return -1;
        }
    }
    if (record->sequence != sector + 1 || record->reserved != 0
        || record->kind < task_added || record->kind > checklist_revision
        || record->length == 0 || record->length > text_limit
        || record->text[record->length] != '\0'
        || record->checksum != checksum(record)) {
        return -1;
    }
    for (pos = 0; pos < record->length; ++pos) {
        unsigned char byte = (unsigned char)record->text[pos];
        if (byte < ' ' || byte == 127) {
            return -1;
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
    if (journal->capacity == 0) {
        write_text("ROBOT_STATE_UNAVAILABLE\nRecovery: no state disk. Changes disabled.\n");
        return;
    }
    for (uint32_t sector = 0; sector < journal->capacity; ++sector) {
        int status = read_record(sector, &record);
        if (status == 0) {
            end_of_log = 1;
            continue;
        }
        if (status < 0 || end_of_log || !record_applies(journal, &record)) {
            write_text("ROBOT_STATE_UNAVAILABLE\nRecovery: journal unreadable. Changes disabled.\n");
            return;
        }
        apply_record(journal, &record);
    }
    journal->healthy = 1;
    write_text("ROBOT_CHECKLIST_READY\n");
}

static void show_records(struct journal *journal, uint8_t kind)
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
    for (uint32_t sector = first; sector < last; ++sector) {
        struct record record;
        if (read_record(sector, &record) != 1) {
            journal->healthy = 0;
            write_text("state unavailable\n");
            return;
        }
        if (record.kind == kind) {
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
    for (size_t i = 0; i < sizeof(record.magic); ++i) {
        record.magic[i] = record_magic[i];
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
    if (call(USER_SYS_BLOCK_WRITE, journal->count, (uintptr_t)&record) != 0
        || call(USER_SYS_BLOCK_FLUSH, 0, 0) != 0) {
        journal->healthy = 0;
        write_text("save uncertain; restart to check disk\n");
        return;
    }
    apply_record(journal, &record);
    write_text("saved #");
    write_number(record.sequence);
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
        write_text("status: show the saved workspace and journal capacity\n");
    } else if (starts_with(line, "status") && line[6] == '\0') {
        write_text("ROBOT_WORKSPACE_BEGIN\n");
        write_text("journal ");
        write_number(journal->count);
        write_text("/");
        write_number(journal->capacity);
        write_text(journal->healthy ? " ready\n" : " unavailable\n");
        show_records(journal, task_added);
        show_records(journal, memory_note);
        show_records(journal, session_checkpoint);
        if (journal->healthy && journal->revision != 0) {
            struct record version;
            if (read_record(journal->revision - 1, &version) == 1) {
                write_text("checklist-version: ");
                write_text(version.text);
                write_text("\n");
            }
        }
        write_text("ROBOT_WORKSPACE_END\n");
    } else if (starts_with(line, "checklist") && line[9] == '\0') {
        show_records(journal, task_added);
    } else if (starts_with(line, "task-add ")) {
        save_record(journal, task_added, line + 9);
    } else if (starts_with(line, "done ")) {
        save_record(journal, task_done, line + 5);
    } else if (starts_with(line, "remember ")) {
        save_record(journal, memory_note, line + 9);
    } else if (starts_with(line, "memory") && line[6] == '\0') {
        show_records(journal, memory_note);
    } else if (starts_with(line, "checkpoint ")) {
        save_record(journal, session_checkpoint, line + 11);
    } else if (starts_with(line, "resume") && line[6] == '\0') {
        show_records(journal, session_checkpoint);
    } else if (starts_with(line, "echo ")) {
        write_text("echo: ");
        write_text(line + 5);
        write_text("\n");
    } else if (starts_with(line, "ticks") && line[5] == '\0') {
        write_text("ticks: ");
        write_number(call(USER_SYS_TICKS, 0, 0));
        write_text("\n");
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
    journal.capacity = (uint32_t)(capacity > ROBOT_JOURNAL_MAX_SECTORS
                                 ? ROBOT_JOURNAL_MAX_SECTORS : capacity);
    for (size_t i = 0; i < sizeof(journal.tasks); ++i) {
        journal.tasks[i] = 0;
    }
    size_t length = 0;
    int overflow = 0;
    replay(&journal);
    if (journal.healthy) {
        write_text("Startup checklist\n");
        show_records(&journal, task_added);
        show_records(&journal, session_checkpoint);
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
