import re
from collections import ChainMap


class UnsupportedScopeError(ValueError):
    pass


class AMLNode:
    def __init__(self, kind, start, end, body, width, name, parent=None, path=(), context=(), fields=(), has_exec=False, exec_spans=None, table=0):
        self.kind = kind
        self.start = start
        self.end = end
        self.body = body
        self.width = width
        self.name = name
        self.parent = parent
        self.path = path
        self.context = context
        self.fields = fields
        self.has_exec = has_exec
        self.exec_spans = [] if exec_spans is None else exec_spans
        self.table = table
        self.deferred = None

    @property
    def declarations(self):
        if self.kind == "Scope":
            return ()

        if self.name is not None:
            return (self.path,)

        if not self.fields:
            return ()

        return tuple(self.context + (segment,) for segment in self.fields)


class ACPIScope:
    NAME_SEGMENT_RE = re.compile(rb"[A-Z_][A-Z0-9_]{3}")
    SCOPE_OPENING_KINDS = {
        "Scope",
        "Device",
        "Processor",
        "PowerResource",
        "ThermalZone",
        "Method"
    }
    CONTROL_KINDS = {
        "If",
        "Else",
        "While",
        "Method"
    }
    MODULE_CONTROL_KINDS = {
        "If",
        "Else",
        "While"
    }
    MOVABLE_KINDS = {
        "Device",
        "Processor",
        "PowerResource",
        "ThermalZone",
        "Method",
        "Mutex",
        "Event"
    }
    FIELD_KINDS = {
        "Field",
        "BankField",
        "IndexField"
    }
    CONTROL_OPCODES = {
        b"\xa0",
        b"\xa1",
        b"\xa2"
    }
    EXT_CONTAINER_SPECS = {
        0x82: ("Device", 0),
        0x83: ("Processor", 6),
        0x84: ("PowerResource", 3),
        0x85: ("ThermalZone", 0)
    }
    EXT_FIELD_KINDS = {
        0x81: "Field",
        0x86: "IndexField",
        0x87: "BankField"
    }
    PREDEFINED_PATHS = {
        (b"_SB_",),
        (b"_PR_",),
        (b"_GPE",),
        (b"_SI_",),
        (b"_TZ_",),
        (b"_REV",),
        (b"_OS_",),
        (b"_GL_",),
        (b"_OSI",)
    }
    SCALAR_OPCODE_SIZES = {
        0x00: 1,
        0x01: 1,
        0x0A: 2,
        0x0B: 3,
        0x0C: 5,
        0x0E: 9,
        0xFF: 1
    }
    LITERAL_OPCODES = frozenset(SCALAR_OPCODE_SIZES) | {
        0x0D,
        0x11,
        0x12,
        0x13
    }
    OPCODE_LENGTHS = {
        "Scope": 1,
        "Method": 1,
        "If": 1,
        "Else": 1,
        "While": 1,
        "Device": 2,
        "Processor": 2,
        "PowerResource": 2,
        "ThermalZone": 2,
        "Field": 2,
        "BankField": 2,
        "IndexField": 2
    }
    EXPRESSION_ARGS = {
        0x70: ("TermArg", "SuperName"),
        0x71: ("NameOrRef",),
        0x72: ("TermArg", "TermArg", "Target"),
        0x73: ("TermArg", "TermArg", "Target"),
        0x74: ("TermArg", "TermArg", "Target"),
        0x75: ("SuperName",),
        0x76: ("SuperName",),
        0x77: ("TermArg", "TermArg", "Target"),
        0x78: ("TermArg", "TermArg", "Target", "Target"),
        0x79: ("TermArg", "TermArg", "Target"),
        0x7A: ("TermArg", "TermArg", "Target"),
        0x7B: ("TermArg", "TermArg", "Target"),
        0x7C: ("TermArg", "TermArg", "Target"),
        0x7D: ("TermArg", "TermArg", "Target"),
        0x7E: ("TermArg", "TermArg", "Target"),
        0x7F: ("TermArg", "TermArg", "Target"),
        0x80: ("TermArg", "Target"),
        0x81: ("TermArg", "Target"),
        0x82: ("TermArg", "Target"),
        0x83: ("TermArg",),
        0x84: ("TermArg", "TermArg", "Target"),
        0x85: ("TermArg", "TermArg", "Target"),
        0x86: ("SuperName", "TermArg"),
        0x87: ("SuperName",),
        0x88: ("TermArg", "TermArg", "Target"),
        0x89: ("TermArg", "ByteData", "TermArg", "ByteData", "TermArg", "TermArg"),
        0x8E: ("NameOrRef",),
        0x90: ("TermArg", "TermArg"),
        0x91: ("TermArg", "TermArg"),
        0x92: ("TermArg",),
        0x93: ("TermArg", "TermArg"),
        0x94: ("TermArg", "TermArg"),
        0x95: ("TermArg", "TermArg"),
        0x96: ("TermArg", "Target"),
        0x97: ("TermArg", "Target"),
        0x98: ("TermArg", "Target"),
        0x99: ("TermArg", "Target"),
        0x9C: ("TermArg", "TermArg", "Target"),
        0x9D: ("TermArg", "SimpleName"),
        0x9E: ("TermArg", "TermArg", "TermArg", "Target"),
        0xA4: ("TermArg",),
        0x5B12: ("NameOrRef", "Target"),
        0x5B1F: ("TermArg",) * 6,
        0x5B20: ("NameString", "SuperName"),
        0x5B21: ("TermArg",),
        0x5B22: ("TermArg",),
        0x5B23: ("SuperName", "WordData"),
        0x5B24: ("SuperName",),
        0x5B25: ("SuperName", "TermArg"),
        0x5B26: ("SuperName",),
        0x5B27: ("SuperName",),
        0x5B28: ("TermArg", "Target"),
        0x5B29: ("TermArg", "Target"),
        0x5B2A: ("SuperName",),
        0x5B30: (),
        0x5B31: (),
        0x5B32: ("ByteData", "DWordData", "TermArg"),
        0x5B33: ()
    }
    DATA_WIDTHS = {
        "ByteData": 1,
        "WordData": 2,
        "DWordData": 4
    }

    def _unwrap_conditional_blocks(self, raw, nodes, repairs, ssdts):
        if not repairs or not ssdts:
            return raw, nodes, []

        else_starts = {node.start for node in nodes if node.kind == "Else"}
        blocks = {}

        for node in nodes:
            if node.kind == "If" and node.parent is None and node.end not in else_starts and not node.has_exec:
                blocks[node.start] = node

        if not blocks:
            return raw, nodes, []

        blocks_by_device = {}
        for node in nodes:
            if node.kind != "Device" or not self.is_deferred(node):
                continue

            control_ancestors = [ancestor for ancestor in self.iter_ancestors(
                node) if ancestor.kind in self.CONTROL_KINDS]
            if len(control_ancestors) == 1 and control_ancestors[0].start in blocks:
                blocks_by_device.setdefault(node.path, set()).add(
                    control_ancestors[0].start)

        block_by_device = {}
        for path, starts in blocks_by_device.items():
            if len(starts) == 1:
                block_by_device[path] = next(iter(starts))

        if not block_by_device:
            return raw, nodes, []

        repair_paths = {scope.path for scope in repairs}
        matched_blocks = set()

        for path in repair_paths:
            for device_path, block_start in block_by_device.items():
                if path[:len(device_path)] == device_path:
                    matched_blocks.add(block_start)

        if not matched_blocks:
            return raw, nodes, []

        targets_by_block = {}
        for _, _, missing in ssdts:
            for scope in missing:
                block_start = block_by_device.get(scope.path)
                if block_start not in matched_blocks:
                    continue

                targets_by_block.setdefault(
                    block_start, {}).setdefault(scope.path, scope)

        unwrapped = []
        edits = []

        for start, scope_map in sorted(targets_by_block.items()):
            if repair_paths.intersection(scope_map):
                continue

            block = blocks[start]
            header_end = block.exec_spans[0][1]
            scopes = list(scope_map.values())

            unwrapped.append((block, header_end, scopes))
            edits.append((
                block.start,
                header_end,
                b"\xa3" * (header_end - block.start),
                "unwrap",
                self._get_common_prefix([scope.path[:-1] for scope in scopes]),
                scopes
            ))

        if not edits:
            return raw, nodes, []

        updated = bytearray(raw)
        for start, end, replacement, _, _, _ in edits:
            updated[start:end] = replacement

        updated[9] = 0
        updated[9] = (-sum(updated)) & 255
        updated_raw = bytes(updated)

        try:
            updated_nodes = self.parse_aml(updated_raw)
        except UnsupportedScopeError:
            return raw, nodes, []

        spans = [(block.start, block.end) for block, _, _ in unwrapped]
        static_counts = {}
        unwrapped_static = set()

        for node in updated_nodes:
            if self.is_deferred(node):
                continue

            in_unwrapped = any(span_start <= node.start <
                               span_end for span_start, span_end in spans)
            for path in node.declarations:
                static_counts[path] = static_counts.get(path, 0) + 1
                if in_unwrapped:
                    unwrapped_static.add(path)

        for path in unwrapped_static:
            if static_counts[path] > 1:
                return raw, nodes, []

        remaining_repairs = self.find_unavailable_scopes(
            updated_nodes, defer_missing=True)
        for scope in remaining_repairs:
            if any(span_start <= scope.start < span_end for span_start, span_end in spans):
                return raw, nodes, []

        try:
            patches = self._split_patches(raw, nodes, edits)
        except UnsupportedScopeError:
            return raw, nodes, []

        if self.apply_patches(raw, patches) != updated_raw:
            return raw, nodes, []

        return updated_raw, updated_nodes, patches

    def generate_scope_patches(self, acpi_tables):
        if not acpi_tables:
            return []

        if isinstance(acpi_tables, dict):
            if isinstance(acpi_tables.get("raw"), bytes):
                entries = (acpi_tables,)
            else:
                entries = acpi_tables.values()
        else:
            entries = acpi_tables

        raw = None
        ssdt_raws = []

        for item in entries:
            table_raw = item.get("raw") if isinstance(item, dict) else item
            if not isinstance(table_raw, bytes) or len(table_raw) < 36:
                continue

            if table_raw[:4] == b"DSDT" and raw is None:
                raw = table_raw
            elif table_raw[:4] == b"SSDT":
                ssdt_raws.append(table_raw)

        if raw is None:
            return []

        try:
            initial_nodes = self.parse_aml(raw)
            initial_repairs = self.find_unavailable_scopes(
                initial_nodes, defer_missing=True)

            ssdts = []
            if initial_repairs:
                ssdts = self._parse_ssdts(
                    raw, initial_nodes, initial_repairs, ssdt_raws)
            working_raw, nodes, unwrap_patches = self._unwrap_conditional_blocks(
                raw, initial_nodes, initial_repairs, ssdts)

            repairs = initial_repairs
            if unwrap_patches:
                repairs = self.find_unavailable_scopes(
                    nodes, defer_missing=True)
                if repairs:
                    ssdts = self._parse_ssdts(
                        working_raw, nodes, repairs, ssdt_raws)

            block_patches = self._separate_module_blocks(
                working_raw, nodes, repairs)
            if not initial_repairs and not block_patches:
                return []

            edits = []
            scope_patches = []

            if block_patches:
                working_raw = self.apply_patches(working_raw, block_patches)
                if repairs:
                    nodes = self.parse_aml(working_raw)
                    repairs = self.find_unavailable_scopes(
                        nodes, defer_missing=True)

            if repairs:
                tables = [(working_raw, nodes)]
                tables.extend((data, parsed) for data, parsed, _ in ssdts)
                edits, scope_patches = self._plan_scope_patches(
                    working_raw, tables, repairs)
        except RecursionError as error:
            raise UnsupportedScopeError(
                "ACPI table nesting is too deep to process safely") from error

        expected = bytearray(working_raw)
        for edit in edits:
            expected[edit[0]:edit[1]] = edit[2]

        expected[9] = 0
        expected[9] = (-sum(expected)) & 255

        patches = unwrap_patches + block_patches + scope_patches
        if not patches or self.apply_patches(raw, patches) != bytes(expected):
            raise UnsupportedScopeError(
                "Generated patches did not match the expected DSDT result")

        formatted_patches = []
        for patch in patches:
            formatted_patches.append({
                key: value.hex().upper() if isinstance(value, bytes) else value
                for key, value in patch.items()
            })

        return formatted_patches

    def apply_patches(self, raw, patches):
        output = raw

        for patch in patches:
            find_bytes = patch["Find"]
            replace_bytes = patch["Replace"]
            count = patch.get("Count", 0)

            if not find_bytes or len(find_bytes) != len(replace_bytes) or count < 0:
                raise UnsupportedScopeError(
                    "Invalid ACPI patch: Find and Replace must be non-empty and the same length")

            hits = output.count(find_bytes)
            if hits == 0 or (count and hits < count):
                raise UnsupportedScopeError(
                    "ACPI patch did not match the table")

            if count == 0:
                output = output.replace(find_bytes, replace_bytes)
            else:
                output = output.replace(find_bytes, replace_bytes, count)

        patched = bytearray(output)
        patched[9] = 0
        patched[9] = (-sum(patched)) & 255

        return bytes(patched)

    def _add_known_paths(self, known_paths, paths):
        for path in paths:
            for length in range(len(path), 0, -1):
                prefix = path[:length]
                if prefix in known_paths:
                    break

                known_paths.add(prefix)

    def _parse_ssdts(self, raw, nodes, repairs, ssdt_raws):
        if not ssdt_raws:
            return []

        namespace = {}
        for node in nodes:
            if not self.is_deferred(node) and not self._find_enclosing_scope(node.start, repairs):
                self._declare(namespace, node, raw)

        tables = []
        for data in ssdt_raws:
            parsed = self.parse_aml(data, namespace)
            missing = self.find_unavailable_scopes(
                parsed, known_paths=namespace, defer_missing=True)
            tables.append((data, parsed, missing))

            if not missing:
                for node in parsed:
                    if not self.is_deferred(node):
                        self._declare(namespace, node, data)

        return tables

    def _declare(self, namespace, node, raw):
        arity = 0
        if node.kind == "Method":
            arity = raw[node.body - 1] & 7
        elif node.kind == "Alias":
            source, _ = self._parse_name_string(raw, node.start + 1, node.body)
            for path in self._get_lookup_paths(node.context, source):
                if path in namespace:
                    arity = namespace[path]
                    break

        for path in node.declarations:
            namespace[path] = arity

            for depth in range(len(path) - 1, 0, -1):
                prefix = path[:depth]
                if prefix in namespace:
                    break

                namespace[prefix] = 0

    def _parse_pkg_length(self, raw, offset, limit):
        if offset >= limit:
            raise UnsupportedScopeError(
                "Unexpected end of AML table while reading package length")

        width = (raw[offset] >> 6) + 1
        if offset + width > limit or (width > 1 and raw[offset] & 0x30):
            raise UnsupportedScopeError("Invalid AML package length encoding")

        value = raw[offset] & (0x3F if width == 1 else 0x0F)
        for byte_index in range(1, width):
            value |= raw[offset + byte_index] << (4 + 8 * (byte_index - 1))

        if value < width or offset + value > limit:
            raise UnsupportedScopeError(
                "AML package extends past the end of its parent block")

        return offset + value, width

    def _parse_name_string(self, raw, offset, limit):
        is_rooted = False
        parent_prefixes = 0

        if offset < limit and raw[offset] == 0x5C:
            is_rooted = True
            offset += 1

        while offset < limit and raw[offset] == 0x5E:
            parent_prefixes += 1
            offset += 1

        if (is_rooted and parent_prefixes) or offset >= limit:
            raise UnsupportedScopeError("Invalid ACPI path prefix in AML")

        lead_byte = raw[offset]
        if lead_byte == 0:
            return (is_rooted, parent_prefixes, ()), offset + 1

        if lead_byte == 0x2E:
            segment_count = 2
            offset += 1
        elif lead_byte == 0x2F:
            if offset + 1 >= limit:
                raise UnsupportedScopeError(
                    "Unexpected end of AML table while reading multi-segment path")
            segment_count = raw[offset + 1]
            offset += 2
            if segment_count < 3:
                raise UnsupportedScopeError(
                    "Invalid multi-segment ACPI path (fewer than 3 segments)")
        else:
            segment_count = 1

        if offset + 4 * segment_count > limit:
            raise UnsupportedScopeError(
                "Unexpected end of AML table while reading ACPI name")

        if segment_count == 1:
            segment = raw[offset:offset + 4]
            if not self.NAME_SEGMENT_RE.fullmatch(segment):
                raise UnsupportedScopeError("Invalid characters in ACPI name")
            return (is_rooted, parent_prefixes, (segment,)), offset + 4

        segments = []
        end_offset = offset + 4 * segment_count
        for pos in range(offset, end_offset, 4):
            segment = raw[pos:pos + 4]
            if not self.NAME_SEGMENT_RE.fullmatch(segment):
                raise UnsupportedScopeError("Invalid characters in ACPI name")
            segments.append(segment)

        return (is_rooted, parent_prefixes, tuple(segments)), end_offset

    def _resolve_direct_path(self, context, name):
        is_rooted, parent_prefixes, segments = name
        if parent_prefixes > len(context):
            raise UnsupportedScopeError("ACPI path traverses above root")

        if not is_rooted and not parent_prefixes and not segments:
            return ()

        if is_rooted:
            base_path = ()
        elif parent_prefixes:
            base_path = context[:len(context) - parent_prefixes]
        else:
            base_path = context

        return base_path + segments

    def _get_lookup_paths(self, context, name):
        is_rooted, parent_prefixes, segments = name
        if not is_rooted and not parent_prefixes and len(segments) == 1:
            return [context[:depth] + segments for depth in range(len(context), -1, -1)]

        return [self._resolve_direct_path(context, name)]

    def iter_ancestors(self, node):
        current = node.parent
        while current is not None:
            yield current
            current = current.parent

    def is_deferred(self, node):
        if node.deferred is not None:
            return node.deferred

        current = node.parent
        while current is not None:
            if current.kind in self.CONTROL_KINDS:
                return True
            current = current.parent

        return False

    def format_acpi_path(self, path):
        return "\\" + ".".join(segment.decode("ascii") for segment in path)

    def _find_enclosing_scope(self, offset, scopes):
        for scope in scopes:
            if scope.start <= offset < scope.end:
                return scope

        return None

    def _parse_bit_width(self, raw, offset, end):
        if offset >= end:
            raise UnsupportedScopeError(
                "Unexpected end of AML table while reading field bit width")

        width = (raw[offset] >> 6) + 1
        if offset + width > end or (width > 1 and raw[offset] & 0x30):
            raise UnsupportedScopeError(
                "Invalid field bit width encoding in AML")

        return width

    def _parse_field_list(self, raw, offset, end, kind, skip_expression, context):
        _, offset = self._parse_name_string(raw, offset, end)

        if kind in {"IndexField", "BankField"}:
            _, offset = self._parse_name_string(raw, offset, end)

        if kind == "BankField":
            offset = skip_expression(offset, end, context)

        if offset >= end:
            raise UnsupportedScopeError(
                "Unexpected end of AML table in Field header")

        offset += 1
        fields = []
        zero_offsets = []

        while offset < end:
            opcode = raw[offset]

            if opcode == 0x00:
                width = self._parse_bit_width(raw, offset + 1, end)
                if width == 1 and raw[offset + 1] == 0:
                    zero_offsets.append((offset, offset + 2))
                offset += 1 + width
            elif opcode in {0x01, 0x03}:
                offset += 3 if opcode == 0x01 else 4
            elif opcode == 0x02:
                if offset + 1 >= end:
                    raise UnsupportedScopeError(
                        "Unexpected end of AML table in ConnectField entry")
                if raw[offset + 1] == 0x11:
                    offset, _ = self._parse_pkg_length(raw, offset + 2, end)
                else:
                    _, offset = self._parse_name_string(raw, offset + 1, end)
            else:
                if offset + 4 > end or not self.NAME_SEGMENT_RE.fullmatch(raw[offset:offset + 4]):
                    raise UnsupportedScopeError(
                        "Invalid field name in ACPI Field list")
                fields.append(raw[offset:offset + 4])
                offset += 4 + self._parse_bit_width(raw, offset + 4, end)

        if offset != end:
            raise UnsupportedScopeError(
                "ACPI Field list extends past the end of its package")

        return tuple(fields), zero_offsets

    def parse_aml(self, raw, namespace=None):
        if (len(raw) < 36 or raw[:4] not in {b"DSDT", b"SSDT"} or int.from_bytes(raw[4:8], "little") != len(raw) or sum(raw) % 256):
            raise UnsupportedScopeError(
                "Invalid or corrupted AML table (bad header, length, or checksum)")

        symbols = ChainMap(dict.fromkeys(self.PREDEFINED_PATHS, 0))
        symbols[(b"_OSI",)] = 1
        if namespace:
            symbols.update(namespace)

        externals = {}
        controls = []
        nodes = []

        def skip_target(offset, limit, context):
            if offset >= limit:
                raise UnsupportedScopeError(
                    "Unexpected end of AML table while reading target")

            opcode = raw[offset]
            if opcode == 0x00 or 0x60 <= opcode <= 0x6E:
                return offset + 1

            if opcode == 0x5B and offset + 1 < limit and raw[offset + 1] == 0x31:
                return offset + 2

            if opcode in {0x71, 0x83, 0x88}:
                return skip_expression(offset, limit, context)

            _, next_offset = self._parse_name_string(raw, offset, limit)
            return next_offset

        def skip_expression(offset, limit, context):
            if offset >= limit:
                raise UnsupportedScopeError(
                    "Unexpected end of AML table while reading expression")

            opcode = raw[offset]
            if opcode in self.SCALAR_OPCODE_SIZES:
                size = self.SCALAR_OPCODE_SIZES[opcode]
                if offset + size > limit:
                    raise UnsupportedScopeError(
                        "Unexpected end of AML table while reading integer value")

                return offset + size

            if 0x60 <= opcode <= 0x6E:
                return offset + 1

            if opcode == 0x0D:
                null_offset = raw.find(b"\x00", offset + 1, limit)
                if null_offset == -1:
                    raise UnsupportedScopeError(
                        "Unterminated string in AML table")

                return null_offset + 1

            if opcode in {0x11, 0x12, 0x13}:
                pkg_end, _ = self._parse_pkg_length(raw, offset + 1, limit)
                return pkg_end

            cursor = offset + 1
            if opcode == 0x5B:
                if cursor >= limit:
                    raise UnsupportedScopeError(
                        "Unexpected end of AML table after extended opcode prefix")

                opcode = 0x5B00 | raw[cursor]
                cursor += 1

            if opcode in self.EXPRESSION_ARGS:
                for arg in self.EXPRESSION_ARGS[opcode]:
                    if arg == "TermArg" or opcode == 0x5B2A:
                        cursor = skip_expression(cursor, limit, context)
                    elif arg == "NameString":
                        _, cursor = self._parse_name_string(raw, cursor, limit)
                    elif arg in self.DATA_WIDTHS:
                        cursor += self.DATA_WIDTHS[arg]
                        if cursor > limit:
                            raise UnsupportedScopeError(
                                "Unexpected end of AML table while reading {}".format(arg))
                    else:
                        cursor = skip_target(cursor, limit, context)

                return cursor

            if opcode > 0xFF:
                raise UnsupportedScopeError(
                    "Unsupported extended AML opcode 0x{:04X} at offset 0x{:X}".format(opcode, offset))

            name, cursor = self._parse_name_string(raw, offset, limit)
            for path in self._get_lookup_paths(context, name):
                if path in symbols:
                    arity = symbols[path]
                elif path in externals:
                    arity = externals[path]
                else:
                    continue

                for _ in range(arity):
                    cursor = skip_expression(cursor, limit, context)
                break

            return cursor

        def walk_control(node):
            nonlocal symbols

            symbols = symbols.new_child()
            body = node.body
            if node.kind != "Else":
                body = skip_expression(body, node.end, node.context)
                node.exec_spans.append((node.body, body))

            walk_term_list(body, node.end, node)
            symbols = symbols.parents

        def walk_term_list(offset, limit, owner):
            context = ()
            if owner is not None:
                context = owner.path if owner.kind in self.SCOPE_OPENING_KINDS else owner.context

            deferred = owner is not None and (
                owner.deferred or owner.kind in self.CONTROL_KINDS)

            def add_node(node):
                node.parent = owner
                node.context = context
                node.deferred = deferred

                if node.kind == "Scope":
                    candidates = self._get_lookup_paths(context, node.name)
                    node.path = next(
                        (path for path in candidates if path in symbols), candidates[0])
                else:
                    if node.name is not None:
                        node.path = self._resolve_direct_path(
                            context, node.name)
                    self._declare(symbols, node, raw)

                nodes.append(node)

            while offset < limit:
                opcode = raw[offset]

                if opcode == 0xA3:
                    offset += 1
                    continue

                if opcode == 0x15:
                    name, next_offset = self._parse_name_string(
                        raw, offset + 1, limit)
                    if next_offset + 2 > limit:
                        raise UnsupportedScopeError(
                            "Unexpected end of AML table in External declaration")

                    arity = raw[next_offset + 1] if raw[next_offset] == 0x08 else 0
                    if arity > 7:
                        raise UnsupportedScopeError(
                            "Invalid method argument count in External declaration")

                    _, parent_prefixes, _ = name
                    if parent_prefixes <= len(context):
                        path = self._resolve_direct_path(context, name)
                        externals[path] = arity

                    offset = next_offset + 2
                    continue

                if opcode == 0x10:
                    end, width = self._parse_pkg_length(raw, offset + 1, limit)
                    name, body = self._parse_name_string(
                        raw, offset + 1 + width, end)

                    node = AMLNode("Scope", offset, end, body, width, name)
                    add_node(node)
                    walk_term_list(body, end, node)

                    if owner is not None and node.has_exec:
                        owner.has_exec = True

                    offset = end
                    continue

                if opcode == 0x14:
                    end, width = self._parse_pkg_length(raw, offset + 1, limit)
                    name, body = self._parse_name_string(
                        raw, offset + 1 + width, end)
                    if body >= end:
                        raise UnsupportedScopeError(
                            "Unexpected end of AML table in Method header")

                    add_node(AMLNode("Method", offset,
                             end, body + 1, width, name))
                    offset = end
                    continue

                if opcode in {0xA0, 0xA1, 0xA2}:
                    kind = ("If", "Else", "While")[opcode - 0xA0]
                    end, width = self._parse_pkg_length(raw, offset + 1, limit)
                    body = offset + 1 + width

                    node = AMLNode(kind, offset, end, body, width, None)
                    add_node(node)

                    if deferred or (kind == "If" and raw.startswith(b"\x00\x15", body, end)):
                        walk_control(node)
                    else:
                        controls.append(node)

                    if kind == "While" and owner is not None:
                        owner.has_exec = True

                    offset = end
                    continue

                if opcode == 0x08:
                    name, body = self._parse_name_string(
                        raw, offset + 1, limit)
                    if body >= limit:
                        raise UnsupportedScopeError(
                            "Unexpected end of AML table in Name declaration")

                    is_literal = raw[body] in self.LITERAL_OPCODES
                    end = skip_expression(body, limit, context)
                    add_node(AMLNode("Name", offset, end, body, 0, name))

                    if not is_literal and owner is not None:
                        owner.has_exec = True

                    offset = end
                    continue

                if opcode == 0x06:
                    _, source_end = self._parse_name_string(
                        raw, offset + 1, limit)
                    name, end = self._parse_name_string(raw, source_end, limit)

                    add_node(AMLNode("Alias", offset, end, source_end, 0, name))
                    offset = end
                    continue

                if opcode in {0x8A, 0x8B, 0x8C, 0x8D, 0x8F}:
                    name_offset = skip_expression(offset + 1, limit, context)
                    name_offset = skip_expression(name_offset, limit, context)
                    name, end = self._parse_name_string(
                        raw, name_offset, limit)

                    add_node(AMLNode("CreateField", offset, end, offset, 0, name))
                    offset = end
                    continue

                if opcode == 0x5B and offset + 1 < limit:
                    ext_opcode = raw[offset + 1]

                    container_spec = self.EXT_CONTAINER_SPECS.get(ext_opcode)
                    if container_spec is not None:
                        kind, extra_header = container_spec
                        end, width = self._parse_pkg_length(
                            raw, offset + 2, limit)
                        name, body = self._parse_name_string(
                            raw, offset + 2 + width, end)
                        body += extra_header
                        if body > end:
                            raise UnsupportedScopeError(
                                "Unexpected end of AML table in device or resource header")

                        node = AMLNode(kind, offset, end, body, width, name)
                        add_node(node)
                        walk_term_list(body, end, node)

                        if owner is not None and node.has_exec:
                            owner.has_exec = True

                        offset = end
                        continue

                    field_kind = self.EXT_FIELD_KINDS.get(ext_opcode)
                    if field_kind is not None:
                        end, width = self._parse_pkg_length(
                            raw, offset + 2, limit)
                        body = offset + 2 + width

                        node = AMLNode(field_kind, offset,
                                       end, body, width, None)
                        node.fields, node.zero_offsets = self._parse_field_list(
                            raw, body, end, field_kind, skip_expression, context)
                        add_node(node)
                        offset = end
                        continue

                    if ext_opcode == 0x80:
                        name, body = self._parse_name_string(
                            raw, offset + 2, limit)
                        if body >= limit:
                            raise UnsupportedScopeError(
                                "Unexpected end of AML table in OperationRegion declaration")

                        end = skip_expression(body + 1, limit, context)
                        end = skip_expression(end, limit, context)

                        add_node(AMLNode("OperationRegion",
                                 offset, end, body, 0, name))
                        offset = end
                        continue

                    if ext_opcode == 0x88:
                        name, body = self._parse_name_string(
                            raw, offset + 2, limit)
                        end = body
                        for _ in range(3):
                            end = skip_expression(end, limit, context)

                        add_node(AMLNode("DataTableRegion",
                                 offset, end, body, 0, name))
                        offset = end
                        continue

                    if ext_opcode == 0x01:
                        name, body = self._parse_name_string(
                            raw, offset + 2, limit)
                        if body + 1 > limit:
                            raise UnsupportedScopeError(
                                "Unexpected end of AML table in Mutex declaration")

                        add_node(AMLNode("Mutex", offset,
                                 body + 1, body, 0, name))
                        offset = body + 1
                        continue

                    if ext_opcode == 0x02:
                        name, body = self._parse_name_string(
                            raw, offset + 2, limit)

                        add_node(AMLNode("Event", offset, body, body, 0, name))
                        offset = body
                        continue

                    if ext_opcode == 0x13:
                        name_offset = offset + 2
                        for _ in range(3):
                            name_offset = skip_expression(
                                name_offset, limit, context)

                        name, end = self._parse_name_string(
                            raw, name_offset, limit)

                        add_node(
                            AMLNode("CreateField", offset, end, offset, 0, name))
                        offset = end
                        continue

                if opcode in {0xA5, 0x9F, 0xCC}:
                    statement_end = offset + 1
                else:
                    statement_end = skip_expression(offset, limit, context)

                if owner is not None:
                    owner.has_exec = True
                    owner.exec_spans.append((offset, statement_end))

                offset = statement_end

        walk_term_list(36, len(raw), None)

        for node in controls:
            walk_control(node)

        nodes.sort(key=lambda node: node.start)

        return nodes

    def find_unavailable_scopes(self, nodes, guarded_ranges=(), known_paths=(), defer_missing=False):
        known = set(self.PREDEFINED_PATHS) | {()}
        if known_paths:
            known.update(known_paths)

        aliases = set()
        missing_scopes = []
        skip_until = 0

        for node in nodes:
            if node.start < skip_until or self.is_deferred(node):
                continue

            if any(range_start <= node.start < range_end for range_start, range_end in guarded_ranges):
                continue

            if node.kind == "Scope":
                if any(node.path[:len(alias_path)] == alias_path for alias_path in aliases):
                    raise UnsupportedScopeError(
                        "Cannot fix Scope because its target uses an Alias")

                if node.path not in known:
                    missing_scopes.append(node)
                    if defer_missing:
                        skip_until = node.end
            else:
                self._add_known_paths(known, node.declarations)
                if node.kind == "Alias":
                    aliases.add(node.path)

        return missing_scopes

    def _encode_pkg_length(self, total_length, width):
        upper_limit = 0x40 if width == 1 else 1 << (4 + 8 * (width - 1))
        if not width <= total_length < upper_limit:
            raise UnsupportedScopeError(
                "Updated package length does not fit in the existing AML size field")

        if width == 1:
            return bytes([total_length])

        lead_byte = ((width - 1) << 6) | (total_length & 0x0F)
        return bytes([lead_byte]) + (total_length >> 4).to_bytes(width - 1, "little")

    def _wrap_package(self, opcode, body, width=None):
        candidate_widths = (width,) if width is not None else range(1, 5)
        for size in candidate_widths:
            try:
                return opcode + self._encode_pkg_length(size + len(body), size) + body
            except UnsupportedScopeError:
                if width is not None:
                    raise

        raise UnsupportedScopeError("Encoded AML package is too large")

    def _encode_name_path(self, segments):
        if not 1 <= len(segments) <= 255:
            raise UnsupportedScopeError("Invalid ACPI path length")

        if len(segments) > 2:
            prefix = b"/" + bytes([len(segments)])
        elif len(segments) == 2:
            prefix = b"."
        else:
            prefix = b""

        return prefix + b"".join(segments)

    def _find_prefix_start(self, raw, offset, lower_bound):
        if offset > lower_bound and raw[offset - 1] == 0x5C:
            return offset - 1

        while offset > lower_bound and raw[offset - 1] == 0x5E:
            offset -= 1

        return offset

    def _decode_namestring_at(self, raw, segment_offset, lower_bound, upper_bound):
        for back_count in range(16):
            cursor = segment_offset - 4 * back_count
            if cursor < lower_bound or (back_count > 0 and not self.NAME_SEGMENT_RE.fullmatch(raw[cursor:cursor + 4])):
                break

            multi_count = raw[cursor - 1] if cursor >= lower_bound + 2 else 0
            for prefix_len, prefix_opcode, segment_count in ((1, 0x2E, 2), (2, 0x2F, multi_count)):
                if (cursor - prefix_len < lower_bound or raw[cursor - prefix_len] != prefix_opcode or
                        back_count >= segment_count or (prefix_opcode == 0x2F and segment_count < 3) or
                        cursor + 4 * segment_count > upper_bound):
                    continue

                try:
                    name_start = self._find_prefix_start(
                        raw, cursor - prefix_len, lower_bound)
                    name, end = self._parse_name_string(
                        raw, name_start, upper_bound)
                    if end >= segment_offset + 4:
                        return name
                except UnsupportedScopeError:
                    pass

        try:
            name_start = self._find_prefix_start(
                raw, segment_offset, lower_bound)
            name, _ = self._parse_name_string(raw, name_start, upper_bound)
            return name
        except UnsupportedScopeError:
            return None

    def _collect_consumer_spans(self, tables):
        grouped_spans = []

        for table_index, (table_raw, table_nodes) in enumerate(tables):
            table_spans = []
            for node in table_nodes:
                if node.kind == "Method":
                    table_spans.append(
                        (node.body, node.end, node.path, node.path, False))
                elif node.kind == "Alias":
                    table_spans.append(
                        (node.start + 1, node.body, node.context, None, self.is_deferred(node)))
                elif node.kind == "Name":
                    table_spans.append(
                        (node.body, node.end, node.context, None, self.is_deferred(node)))
                else:
                    for span_start, span_end in node.exec_spans:
                        table_spans.append(
                            (span_start, span_end, node.context, None, True))

            if table_spans:
                grouped_spans.append((table_index, table_raw, table_spans))

        return grouped_spans

    def _check_early_consumers(self, consumer_spans, target_scope, export_paths, repairs, suppliers, known_paths):
        needed_paths = set(export_paths)
        via_method_calls = set()
        checked_segments = set()
        queue = list(export_paths)

        while queue:
            segment = queue.pop()[-1]
            if segment in checked_segments:
                continue

            checked_segments.add(segment)

            for table_index, table_raw, table_spans in consumer_spans:
                if segment not in table_raw:
                    continue

                for span_start, span_end, context, method_path, span_is_deferred in table_spans:
                    if table_index == 0 and target_scope.start <= span_start and span_end <= target_scope.end:
                        continue

                    pos = table_raw.find(segment, span_start, span_end)
                    while pos != -1:
                        name = self._decode_namestring_at(
                            table_raw, pos, span_start, span_end)
                        if name is not None:
                            try:
                                candidates = [
                                    self._resolve_direct_path(context, name)]
                                if not name[0] and not name[1] and len(name[2]) == 1:
                                    matched_upward = []
                                    for depth in range(len(context), -1, -1):
                                        candidate_path = context[:depth] + name[2]
                                        if candidate_path in known_paths:
                                            matched_upward.append(
                                                candidate_path)

                                    if matched_upward:
                                        candidates = matched_upward
                            except UnsupportedScopeError:
                                candidates = []

                            matched_path = None
                            for candidate in candidates:
                                if candidate in via_method_calls:
                                    matched_path = candidate
                                    break

                                for prefix_len in range(1, len(candidate) + 1):
                                    if candidate[:prefix_len] in export_paths:
                                        matched_path = candidate[:prefix_len]
                                        break

                                if matched_path is not None:
                                    break

                            if matched_path is not None:
                                if method_path is not None:
                                    if method_path not in needed_paths:
                                        needed_paths.add(method_path)
                                        via_method_calls.add(method_path)
                                        queue.append(method_path)
                                    break

                                receiver = self._find_enclosing_scope(
                                    pos, repairs) if table_index == 0 else None

                                if table_index == 0 and receiver is not None and target_scope.start in suppliers[receiver.start]:
                                    pass
                                elif table_index > 0:
                                    if not span_is_deferred:
                                        raise UnsupportedScopeError(
                                            "An SSDT references an object inside this Scope before it would be created")
                                elif not span_is_deferred or pos < target_scope.start:
                                    if matched_path in via_method_calls:
                                        raise UnsupportedScopeError(
                                            "An earlier method call depends on objects inside this Scope")
                                    raise UnsupportedScopeError(
                                        "Earlier ACPI code depends on objects inside this Scope")

                        pos = table_raw.find(segment, pos + 4, span_end)

    def _validate_repairs(self, tables, repairs, declarations, aliases):
        providers = {}
        suppliers = {}

        def resolve_provider(scope):
            if scope.start in providers:
                return providers[scope.start]

            for candidate in self._get_lookup_paths(scope.context, scope.name):
                if candidate != scope.path and candidate in declarations:
                    raise UnsupportedScopeError("Ambiguous Scope target: could resolve to {} or {}".format(
                        self.format_acpi_path(scope.path),
                        self.format_acpi_path(candidate)
                    ))

            if any(scope.path[:depth] in aliases for depth in range(1, len(scope.path) + 1)):
                raise UnsupportedScopeError(
                    "Target path goes through an Alias and cannot be patched safely")

            owners = [owner for path, owner in declarations.get(
                scope.path, ()) if path == scope.path and owner.table == 0]
            if len(owners) != 1:
                raise UnsupportedScopeError(
                    "Target device is either missing or declared more than once")

            declaration = owners[0]
            if declaration.kind != "Device" or declaration.start >= scope.start:
                raise UnsupportedScopeError(
                    "Expected a conditional Device declaration before this Scope")

            enclosing_controls = [ancestor for ancestor in self.iter_ancestors(
                declaration) if ancestor.kind in self.CONTROL_KINDS]
            source_scope = self._find_enclosing_scope(
                declaration.start, repairs)

            if ((not enclosing_controls and source_scope is None) or
                    any(control.kind != "If" for control in enclosing_controls) or
                    (source_scope is not None and source_scope.end > scope.start)):
                raise UnsupportedScopeError(
                    "Target device must only be wrapped in If blocks")

            for opened_scope in self.iter_ancestors(declaration):
                if opened_scope.kind != "Scope" or opened_scope.path in self.PREDEFINED_PATHS:
                    continue

                has_static_owner = False
                for path, owner in declarations.get(opened_scope.path, ()):
                    if (path == opened_scope.path and owner.table == 0 and owner.start < opened_scope.start and
                            not self.is_deferred(owner) and self._find_enclosing_scope(owner.start, repairs) is None):
                        has_static_owner = True
                        break

                if has_static_owner:
                    continue

                if not self.is_deferred(opened_scope) and self._find_enclosing_scope(opened_scope.start, repairs) is None:
                    raise UnsupportedScopeError(
                        "Target device is inside a Scope whose parent does not exist yet")

                resolve_provider(opened_scope)

            providers[scope.start] = declaration
            return declaration

        for scope in repairs:
            try:
                declaration = resolve_provider(scope)
                source_scope = self._find_enclosing_scope(
                    declaration.start, repairs)
                if source_scope is not None:
                    suppliers[scope.start] = suppliers[source_scope.start] | {
                        source_scope.start}
                else:
                    suppliers[scope.start] = set()
            except UnsupportedScopeError as error:
                raise UnsupportedScopeError("{}: {}".format(
                    self.format_acpi_path(scope.path), error)) from error

        dsdt_nodes = tables[0][1]
        known_paths = set(declarations) | self.PREDEFINED_PATHS
        consumer_spans = self._collect_consumer_spans(tables)

        for target_scope in repairs:
            try:
                if target_scope.has_exec:
                    raise UnsupportedScopeError(
                        "Scope contains executable code that cannot be moved safely")

                exports = [
                    node for node in dsdt_nodes if target_scope.body <= node.start < target_scope.end]

                for node in exports:
                    if node.name is not None and node.kind != "Scope":
                        if node.name[:2] != (False, 0) or len(node.name[2]) != 1:
                            raise UnsupportedScopeError(
                                "Scope declares an object outside its own path, so it cannot be moved safely")

                export_paths = set()
                for node in exports:
                    export_paths.update(node.declarations)

                for export_path in export_paths:
                    for path, owner in declarations.get(export_path, ()):
                        if owner.table:
                            if self.is_deferred(owner):
                                continue
                        elif target_scope.start <= owner.start < target_scope.end:
                            continue
                        elif path not in export_paths:
                            receiver = self._find_enclosing_scope(
                                owner.start, repairs)
                            if receiver is not None and target_scope.start in suppliers[receiver.start]:
                                continue

                        raise UnsupportedScopeError(
                            "Moving this Scope would conflict with an existing declaration")

                has_static_target = any(
                    not self.is_deferred(owner) and (
                        owner.table != 0 or self._find_enclosing_scope(owner.start, repairs) is None)
                    for _, owner in declarations[target_scope.path]
                )

                for _, ssdt_nodes in tables[1:]:
                    for node in ssdt_nodes:
                        if node.kind != "Scope" or self.is_deferred(node):
                            continue

                        if (not has_static_target and node.path == target_scope.path and len(self._get_lookup_paths(node.context, node.name)) == 1):
                            break

                        if any(node.path[:len(export_path)] == export_path for export_path in export_paths):
                            raise UnsupportedScopeError(
                                "An SSDT opens a Scope on an object inside this Scope, so it cannot be delayed")

                self._check_early_consumers(
                    consumer_spans, target_scope, export_paths, repairs, suppliers, known_paths)
            except UnsupportedScopeError as error:
                raise UnsupportedScopeError("{}: {}".format(
                    self.format_acpi_path(target_scope.path), error)) from error

        return providers

    def _get_common_prefix(self, paths):
        prefix = paths[0]
        for path in paths[1:]:
            shared_len = 0
            while shared_len < len(prefix) and shared_len < len(path) and prefix[shared_len] == path[shared_len]:
                shared_len += 1
            prefix = prefix[:shared_len]

        return prefix

    def _find_static_ancestor(self, paths, before_offset, declarations, static_paths, aliases):
        ancestor = self._get_common_prefix(paths)
        while ancestor:
            if not any(ancestor[:depth] in aliases for depth in range(1, len(ancestor) + 1)):
                if ancestor in self.PREDEFINED_PATHS:
                    return ancestor

                if ancestor in static_paths:
                    owners = [owner for path, owner in declarations.get(
                        ancestor, ()) if path == ancestor and owner.table == 0]
                    if len(owners) == 1 and owners[0].kind == "Device" and owners[0].start < before_offset and not self.is_deferred(owners[0]):
                        return ancestor

            ancestor = ancestor[:-1]

        return ()

    def _build_scope_guard(self, raw, scope, context, mode, declarations, fixed_width=False, body=None):
        relative_path = scope.path[len(context):]
        relative_bytes = self._encode_name_path(relative_path)
        width = scope.width if fixed_width else None
        payload = raw[scope.body:scope.end] if body is None else body
        inner_scope = self._wrap_package(
            b"\x10", relative_bytes + payload, width)

        if mode == "condref_parent":
            if not context or len(relative_path) != 1:
                raise UnsupportedScopeError(
                    "Parent CondRefOf guard only works for direct child scopes")

            condref_target = b"^" + \
                self._encode_name_path((context[-1],) + relative_path)

            return self._wrap_package(b"\xa0", b"\x5b\x12" + condref_target + b"\x00" + inner_scope, width)

        if mode == "condref_short":
            if len(relative_path) != 1 or any(context[:depth] + relative_path in declarations for depth in range(len(context))):
                raise UnsupportedScopeError(
                    "Short CondRefOf guard requires a unique single-name target")

            return self._wrap_package(b"\xa0", b"\x5b\x12" + relative_bytes + b"\x00" + inner_scope, width)

        return self._wrap_package(b"\xa0", b"\x01" + inner_scope, width)

    def _extend_producer_if(self, raw, nodes, group, providers, nodes_by_start, declarations):
        first = group[0]
        last = group[-1]

        module_controls = {}
        for node in nodes:
            if node.kind in self.MODULE_CONTROL_KINDS and not self.is_deferred(node):
                module_controls[node.end] = node

        guard = module_controls.get(first.start)
        if guard is None or guard.kind != "If" or guard.parent is not first.parent or guard.has_exec:
            return None

        for scope in group:
            device = providers[scope.start]
            producer = next((ancestor for ancestor in self.iter_ancestors(
                device) if ancestor.kind in self.CONTROL_KINDS), None)

            if producer is guard or self._find_enclosing_scope(device.start, group):
                continue

            parent = device.parent
            if (len(group) != 1 or producer is None or self.is_deferred(producer) or
                    parent.kind != "Device" or parent.parent is not producer or parent.path != scope.path[:-1]):
                return None

            if not any(node.parent is guard and node.kind == "Scope" and node.path == parent.path for node in nodes):
                return None

            predicate = raw[guard.body:guard.exec_spans[0][1]]
            if predicate != raw[producer.body:producer.exec_spans[0][1]]:
                return None

            if (len(predicate) < 6 or predicate[0] != 0x93 or
                    self.SCALAR_OPCODE_SIZES.get(predicate[5]) != len(predicate) - 5):
                return None

            name = predicate[1:5]
            owners = declarations.get((name,), ())
            if len(owners) != 1 or any(len(path) > 1 and path[-1] == name for path in declarations):
                return None

            path, field = owners[0]
            if path != (name,) or field.kind != "Field" or field.table or self.is_deferred(field) or field.start >= producer.start:
                return None

            if raw.count(name, producer.body, guard.start) != raw.count(b"\x93" + name, producer.body, guard.start):
                return None

        next_byte = raw[last.end:last.end + 1]
        if next_byte == b"\xa1":
            return None

        if next_byte in {b"\xa0", b"\xa2"}:
            following_node = nodes_by_start.get(last.end)
            if not following_node or following_node.context != guard.context:
                return None

        previous_control = module_controls.get(guard.start)
        while previous_control is not None:
            if previous_control.context != guard.context:
                return None
            previous_control = module_controls.get(previous_control.start)

        try:
            new_length = self._encode_pkg_length(
                last.end - guard.start - 1, guard.width)
        except UnsupportedScopeError:
            return None

        replacement = bytearray(raw[guard.start:last.end])
        replacement[1:1 + guard.width] = new_length

        return guard.start, last.end, bytes(replacement), "extend_if", guard.context, group

    def _pack_guarded_members(self, raw, group, context, mode, declarations, start, prefix_length, separate_first, align_all, align_last):
        packed = bytearray()

        for index, scope in enumerate(group):
            guard = None
            for fixed_width in (True, False):
                try:
                    guard = self._build_scope_guard(
                        raw, scope, context, mode, declarations, fixed_width=fixed_width)
                    break
                except UnsupportedScopeError:
                    continue

            if guard is None:
                return None

            if (separate_first and index == 0) or (index > 0 and mode == "if_one"):
                min_separator = 1
            else:
                min_separator = 0

            header_overhead = len(guard) - (scope.end - scope.body)
            target_offset = (scope.body - start) - \
                prefix_length - header_overhead
            can_align = align_all and (align_last or index < len(group) - 1)
            if can_align and len(packed) + min_separator <= target_offset:
                padding_size = target_offset - len(packed)
            else:
                padding_size = min_separator

            packed += b"\xa3" * padding_size + guard

        return bytes(packed)

    def _pack_hoisted_scopes(self, raw, start, end, prefix_scopes, group, suffix_scopes, context, declarations, conditional=False):
        if any(scope.path[:len(context)] != context or len(scope.path) <= len(context) for scope in group):
            return None

        span = end - start
        needs_trailing_noop = raw[end:end + 1] in self.CONTROL_OPCODES

        if conditional:
            ancestor_name = self._encode_name_path(context)
            trailing = b"\xa3" if needs_trailing_noop else b""

            for if_width in range(1, 5):
                for scope_width in range(1, 5):
                    prefix_length = 1 + (2 + if_width) + \
                        (1 + scope_width + len(ancestor_name))
                    for mode in ("condref_short", "condref_parent"):
                        inner = self._pack_guarded_members(
                            raw, group, context, mode, declarations, start, prefix_length,
                            separate_first=False, align_all=True, align_last=True
                        )

                        if inner is None:
                            continue

                        remaining = span - \
                            len(trailing) - prefix_length - len(inner)
                        if remaining < 0:
                            continue

                        try:
                            inner_scope = self._wrap_package(
                                b"\x10", ancestor_name + inner + b"\xa3" * remaining, scope_width)
                            replacement = b"\xa3" + \
                                self._wrap_package(
                                    b"\xa0", b"\x01" + inner_scope, if_width) + trailing
                        except UnsupportedScopeError:
                            continue

                        if len(replacement) == span:
                            return start, end, replacement, "guard", context, group

            return None

        if prefix_scopes and prefix_scopes[0].path == context:
            prefix_node = prefix_scopes[0]
            outer_name = raw[prefix_node.start + 1 +
                             prefix_node.width:prefix_node.body]
            outer_widths = [prefix_node.width] + \
                [width for width in range(1, 5) if width != prefix_node.width]
            prefix_bytes = b"".join(raw[node.body:node.end]
                                    for node in prefix_scopes)
        elif prefix_scopes:
            outer_name = self._encode_name_path(context)
            outer_widths = range(1, 5)
            relative_prefix = self._encode_name_path(
                prefix_scopes[0].path[len(context):])
            prefix_payload = b"".join(raw[node.body:node.end]
                                      for node in prefix_scopes)
            prefix_bytes = self._wrap_package(
                b"\x10", relative_prefix + prefix_payload)
        else:
            outer_name = self._encode_name_path(context)
            outer_widths = range(1, 5)
            prefix_bytes = b""

        if not suffix_scopes:
            suffix_bytes = b""
        elif suffix_scopes[0].path == context:
            suffix_bytes = b"".join(raw[node.body:node.end]
                                    for node in suffix_scopes)
        else:
            relative_suffix = self._encode_name_path(
                suffix_scopes[0].path[len(context):])
            suffix_payload = b"".join(raw[node.body:node.end]
                                      for node in suffix_scopes)
            suffix_bytes = self._wrap_package(
                b"\x10", relative_suffix + suffix_payload)

        for width in outer_widths:
            try:
                outer_header = b"\x10" + \
                    self._encode_pkg_length(span - 1, width) + outer_name
            except UnsupportedScopeError:
                continue

            head = outer_header + prefix_bytes
            for mode in ("condref_parent", "condref_short", "if_one"):
                body = self._pack_guarded_members(
                    raw, group, context, mode, declarations, start, len(head),
                    separate_first=bool(prefix_bytes), align_all=not suffix_bytes, align_last=not needs_trailing_noop
                )

                if body is None:
                    continue

                spare = span - len(head) - len(body) - len(suffix_bytes)
                min_spare = 1 if needs_trailing_noop and not suffix_bytes else 0
                if spare < min_spare:
                    continue

                replacement = head + body + b"\xa3" * spare + suffix_bytes
                if len(replacement) == span:
                    edit_kind = "guard" if mode.startswith(
                        "condref") else "defer"
                    return start, end, replacement, edit_kind, context, group

        return None

    def _compact_isolated_scope(self, raw, scope, nodes):
        inner_nodes = [node for node in nodes if scope.start <
                       node.start < scope.end and node.width]

        removed_spans = []
        for node in inner_nodes:
            if node.kind in self.FIELD_KINDS:
                removed_spans.extend(node.zero_offsets)

        if not removed_spans:
            return None

        compacted = bytearray(raw[scope.body:scope.end])
        base_offset = scope.body
        for span_start, span_end in sorted(removed_spans, reverse=True):
            del compacted[span_start - base_offset:span_end - base_offset]

        for node in inner_nodes:
            delta = sum(span_end - span_start for span_start,
                        span_end in removed_spans if node.start <= span_start and span_end <= node.end)
            if not delta:
                continue

            shift = sum(span_end - span_start for span_start,
                        span_end in removed_spans if span_end <= node.start)
            opcode_len = self.OPCODE_LENGTHS[node.kind]

            try:
                encoded_length = self._encode_pkg_length(
                    (node.end - node.start - opcode_len) - delta, node.width)
            except UnsupportedScopeError:
                return None

            length_pos = (node.start - base_offset) - shift + opcode_len
            compacted[length_pos:length_pos + node.width] = encoded_length

        if scope.context == ():
            scope_name = self._encode_name_path(scope.path)
        else:
            scope_name = raw[scope.start + 1 + scope.width:scope.body]

        inner_scope = self._wrap_package(
            b"\x10", scope_name + bytes(compacted))
        trailing = b"\xa3" if raw[scope.end:scope.end +
                                  1] in self.CONTROL_OPCODES else b""

        for guard_body in (b"\x5b\x12" + scope_name + b"\x00" + inner_scope, b"\x01" + inner_scope):
            wrapped = self._wrap_package(b"\xa0", guard_body)
            spare = (scope.end - scope.start) - len(wrapped) - len(trailing)
            if spare >= 1:
                edit_kind = "guard" if guard_body.startswith(
                    b"\x5b\x12") else "defer"
                replacement = b"\xa3" * spare + wrapped + trailing
                return scope.start, scope.end, replacement, edit_kind, scope.path[:-1], [scope]

        return None

    def _find_literal_end(self, raw, offset, end):
        opcode = raw[offset]
        if opcode in self.SCALAR_OPCODE_SIZES:
            return offset + self.SCALAR_OPCODE_SIZES[opcode]

        if opcode == 0x0D:
            null_offset = raw.find(b"\x00", offset + 1, end)
            return null_offset + 1 if null_offset != -1 else None

        if opcode not in {0x11, 0x12}:
            return None

        pkg_end, width = self._parse_pkg_length(raw, offset + 1, end)
        if opcode == 0x11:
            return pkg_end if raw[offset + 1 + width] in self.SCALAR_OPCODE_SIZES else None

        cursor = offset + 2 + width
        while cursor is not None and cursor < pkg_end:
            cursor = self._find_literal_end(raw, cursor, pkg_end)

        return cursor if cursor == pkg_end else None

    def _is_movable_declaration(self, raw, node):
        if node.kind in self.MOVABLE_KINDS:
            return True

        return node.kind == "Name" and self._find_literal_end(raw, node.body, node.end) == node.end

    def _node_touches_path(self, node, target_path):
        node_paths = (
            node.path,) if node.kind == "Scope" else node.declarations
        return any(path[:len(target_path)] == target_path for path in node_paths)

    def _coalesce_scopes(self, raw, nodes, group, declarations, static_paths, aliases):
        target_path = min((scope.path for scope in group), key=len)
        descendants = [scope for scope in group if scope.path != target_path]
        between_chunks = [raw[prev_scope.end:next_scope.start]
                          for prev_scope, next_scope in zip(group, group[1:])]

        if len(descendants) > 1 or (descendants and any(between_chunks)):
            return None

        if any(scope.path[:len(target_path)] != target_path for scope in descendants):
            return None

        first = group[0]
        last = group[-1]
        anchor = None
        for scope in group:
            if scope.path == target_path:
                anchor = scope
                break

        moved_scopes = group if descendants and descendants[0] is group[0] else group[1:]
        group_starts = {scope.start for scope in group}
        inside_nodes = [node for node in nodes if node.start not in group_starts and self._find_enclosing_scope(
            node.start, group)]

        for node in inside_nodes:
            if self._find_enclosing_scope(node.start, moved_scopes) and not self._is_movable_declaration(raw, node):
                return None

        for node in nodes:
            if first.end <= node.start < last.start and self._find_enclosing_scope(node.start, group) is None:
                if self._node_touches_path(node, target_path):
                    return None

        if descendants:
            descendant_path = descendants[0].path
            for node in inside_nodes:
                if not self._find_enclosing_scope(node.start, descendants) and self._node_touches_path(node, descendant_path):
                    return None

        middle_parts = []
        for chunk in between_chunks:
            if chunk[:1] in self.CONTROL_OPCODES:
                middle_parts.append(b"\xa3")
            middle_parts.append(chunk)

        middle_bytes = b"".join(middle_parts)

        merged_parts = []
        for scope in group:
            if scope.path == target_path:
                merged_parts.append(raw[scope.body:scope.end])

        for scope in descendants:
            relative_name = self._encode_name_path(
                scope.path[len(target_path):])
            merged_parts.append(self._wrap_package(
                b"\x10", relative_name + raw[scope.body:scope.end]))

        merged_body = b"".join(merged_parts)

        min_trailing = 1 if raw[last.end:last.end +
                                1] in self.CONTROL_OPCODES else 0
        context = self._find_static_ancestor(
            [target_path[:-1]], first.start, declarations, static_paths, aliases)

        options = []
        if context:
            options.append(("condref_parent", context))
            options.append(("condref_short", context))
        options.append(("if_one", ()))

        for mode, option_context in options:
            try:
                guard = self._build_scope_guard(
                    raw, anchor, option_context, mode, declarations, body=merged_body)
            except UnsupportedScopeError:
                continue

            if option_context:
                wrapped = self._wrap_package(
                    b"\x10", self._encode_name_path(option_context) + guard)
            else:
                wrapped = b"\xa3" + guard

            padding = (last.end - first.start) - \
                len(wrapped) - len(middle_bytes)
            if padding >= min_trailing:
                edit_kind = "guard" if mode.startswith("condref") else "defer"
                replacement = wrapped + middle_bytes + b"\xa3" * padding
                return first.start, last.end, replacement, edit_kind, option_context or target_path[:-1], group

        return None

    def _scope_header(self, path, span):
        name = self._encode_name_path(path)
        for width in range(1, 5):
            try:
                return b"\x10" + self._encode_pkg_length(span - 1, width) + name
            except UnsupportedScopeError:
                continue

        raise UnsupportedScopeError("Encoded AML Scope is too large")

    def _get_guarded_scope(self, raw, block, nodes_by_start, allow_padding=False):
        if not block or block.kind != "If" or block.parent is not None or block.has_exec or len(block.exec_spans) != 1:
            return None

        predicate_end = block.exec_spans[0][1]
        start = predicate_end
        if allow_padding:
            while start < block.end and raw[start] == 0xA3:
                start += 1

        scope = nodes_by_start.get(start)
        if not scope or scope.kind != "Scope" or scope.parent is not block or scope.end != block.end or not scope.path:
            return None

        target = b"\\" + self._encode_name_path(scope.path)
        if raw[block.body:predicate_end] != b"\x5b\x12" + target + b"\x00":
            return None

        return scope

    def _pack_adjacent_guards(self, raw, first, parent, nodes_by_start, declarations, aliases):
        neighbors = []
        end = first.end

        while raw[end:end + 1] in self.CONTROL_OPCODES:
            block = nodes_by_start.get(end)
            scope = self._get_guarded_scope(raw, block, nodes_by_start)
            if (not scope or scope.path[:-2] != parent[:-1] or
                    scope.path[:-1] in aliases or scope.path in aliases):
                return None

            neighbors.append(scope)
            end = block.end

        if not neighbors:
            return None

        prefix = self._scope_header(parent, end - first.start)
        prefix += self._build_scope_guard(raw, first,
                                          parent, "condref_short", declarations) + b"\xa3"

        edits = []
        for scope in neighbors:
            block = scope.parent
            start = first.start + len(prefix) if not edits else block.start

            name = b"^" + self._encode_name_path(scope.path[-2:])
            size = scope.width + len(name) + scope.end - scope.body
            header = b"\x10" + \
                self._encode_pkg_length(size, scope.width) + name

            predicate = raw[block.body:scope.start]
            available = scope.body - start - 1 - block.width - len(header)

            if not edits and len(predicate) > available:
                predicate = b"\x5b\x12" + name + b"\x00"

            if len(predicate) > available:
                return None

            header = b"\xa3" * (available - len(predicate)) + header
            if not edits:
                length = self._encode_pkg_length(
                    block.end - start - 1, block.width)
                data = prefix + b"\xa0" + length + predicate + header
                edits.append((first.start, scope.body, data,
                             "guard", parent, [first]))
            else:
                edits.append((scope.start, scope.body, header,
                             "rebase", parent[:-1], [scope]))

        return edits

    def _separate_repeated_scope(self, raw, earlier, later, nodes_by_start, declarations, aliases):
        start, end, _, kind, parent, pair = earlier
        tail_start, tail_end, _, tail_kind, context, siblings = later

        if kind != "guard" or len(pair) != 2 or tail_kind != "defer":
            return None

        first, repeat = pair
        if (first.parent is not None or first.path != repeat.path or first.end >= repeat.start or
                parent != first.path[:-1] or context != parent[:-1] or
                tail_start != end or tail_start != siblings[0].start or tail_end != siblings[-1].end or
                any(scope.parent is not None or scope.path[:-2] != context for scope in siblings) or
                raw[tail_end:tail_end + 1] in self.CONTROL_OPCODES):
            return None

        early = self._pack_adjacent_guards(
            raw, first, parent, nodes_by_start, declarations, aliases)
        if not early:
            return None

        span = tail_end - repeat.start
        head = self._scope_header(context, span)
        guard = self._build_scope_guard(
            raw, repeat, parent, "condref_short", declarations)
        head += self._wrap_package(b"\x10", parent[-1] + guard)

        body = self._pack_guarded_members(
            raw, siblings, context, "if_one", declarations, repeat.start, len(
                head),
            separate_first=True, align_all=True, align_last=True
        )

        if body is None or len(head) + len(body) != span:
            return None

        if sum(len(edit[2]) for edit in early) + span >= tail_end - start:
            return None

        return early + [(repeat.start, tail_end, head + body, "defer", context, [repeat] + siblings)]

    def _collect_static_scope_run(self, siblings, start_index, step, repairs):
        run = []
        index = start_index

        while 0 <= index < len(siblings):
            node = siblings[index]
            if node.kind != "Scope" or self.is_deferred(node) or self._find_enclosing_scope(node.start, repairs):
                break

            if run:
                if node.path != run[-1].path:
                    break

                expected_adjacent = node.start == run[-1].end if step > 0 else node.end == run[-1].start
                if not expected_adjacent:
                    break

            run.append(node)
            index += step

        return list(reversed(run)) if step < 0 else run

    def _separate_module_blocks(self, raw, nodes, repairs):
        nodes_by_start = {node.start: node for node in nodes}
        edits = []
        devices = set()

        for node in nodes:
            if self.is_deferred(node):
                continue

            if node.kind == "Device":
                if not self._find_enclosing_scope(node.start, repairs):
                    devices.add(node.path)
                continue

            if node.kind not in self.MODULE_CONTROL_KINDS or not node.context:
                continue

            block = nodes_by_start.get(node.end)
            scope = self._get_guarded_scope(
                raw, block, nodes_by_start, allow_padding=True)
            if not scope or len(scope.path) < 2 or scope.name != (False, 0, scope.path):
                continue

            if self._find_enclosing_scope(node.start, repairs):
                continue

            if scope.start > block.exec_spans[0][1]:
                predicate = raw[block.body:scope.start - 1]
            elif scope.path in devices:
                predicate = b"\x5b\x12" + self._encode_name_path(scope.path) + b"\x00"
            else:
                continue

            length = self._encode_pkg_length(block.end - block.start - 2, block.width)
            header = b"\xa3\xa0" + length + predicate
            edits.append((block.start, scope.start, header, "rebase", (), [scope]))

        return self._split_patches(raw, nodes, edits) if edits else []

    def _plan_scope_patches(self, raw, tables, repairs):
        nodes = tables[0][1]
        declarations = {path: [] for path in self.PREDEFINED_PATHS}
        aliases = set()
        static_paths = set(self.PREDEFINED_PATHS) | {()}

        for table_index, (_, table_nodes) in enumerate(tables):
            for node in table_nodes:
                node.table = table_index
                if node.kind == "Alias":
                    aliases.add(node.path)

                node_declarations = node.declarations
                if not node_declarations:
                    continue

                for path in node_declarations:
                    entry = (path, node)
                    for size in range(1, len(path) + 1):
                        prefix = path[:size]
                        bucket = declarations.get(prefix)
                        if bucket is None:
                            declarations[prefix] = [entry]
                        else:
                            bucket.append(entry)

                if table_index == 0 and not self.is_deferred(node) and self._find_enclosing_scope(node.start, repairs) is None:
                    self._add_known_paths(static_paths, node_declarations)

        siblings_by_parent = {}
        nodes_by_start = {}
        for node in nodes:
            siblings_by_parent.setdefault(id(node.parent), []).append(node)
            nodes_by_start[node.start] = node

        providers = self._validate_repairs(
            tables, repairs, declarations, aliases)

        edits = []
        used_ranges = []
        repair_index = 0

        def is_range_free(start_offset, end_offset):
            return not any(start_offset < used_end and end_offset > used_start for used_start, used_end in used_ranges)

        while repair_index < len(repairs):
            first = repairs[repair_index]
            group = [first]
            group_paths = {first.path}

            for scope in repairs[repair_index + 1:]:
                if scope.start != group[-1].end or scope.parent is not first.parent or scope.path in group_paths:
                    break

                group.append(scope)
                group_paths.add(scope.path)

            siblings = siblings_by_parent[id(first.parent)]
            first_index = siblings.index(first)
            last_index = siblings.index(group[-1])

            chosen_edit = self._extend_producer_if(
                raw, nodes, group, providers, nodes_by_start, declarations)
            if chosen_edit and not is_range_free(chosen_edit[0], chosen_edit[1]):
                chosen_edit = None

            if chosen_edit is None:
                windows = []

                if first_index > 0 and siblings[first_index - 1].end == first.start:
                    prefix_run = self._collect_static_scope_run(
                        siblings, first_index - 1, -1, repairs)
                    for count in range(1, len(prefix_run) + 1):
                        windows.append(
                            (prefix_run[-count].start, group[-1].end, prefix_run[-count:], []))

                if len(group) > 1:
                    windows.append((first.start, group[-1].end, [], []))

                if last_index + 1 < len(siblings) and siblings[last_index + 1].start == group[-1].end:
                    suffix_run = self._collect_static_scope_run(
                        siblings, last_index + 1, 1, repairs)
                    for count in range(1, len(suffix_run) + 1):
                        windows.append(
                            (first.start, suffix_run[count - 1].end, [], suffix_run[:count]))

                best_rank = None
                for window_start, window_end, prefix_scopes, suffix_scopes in windows:
                    if not is_range_free(window_start, window_end):
                        continue

                    candidate = None
                    if not prefix_scopes and not suffix_scopes and len(group) > 1:
                        parent_paths = [scope.path[:-1] for scope in group]
                        deep_context = self._get_common_prefix(parent_paths)
                        static_context = self._find_static_ancestor(
                            parent_paths, window_start, declarations, static_paths, aliases)

                        can_use_conditional_context = (len(deep_context) > len(static_context) and
                                                       all(scope.path[:-1] == deep_context for scope in group) and
                                                       not any(deep_context[:depth] in aliases for depth in range(1, len(deep_context) + 1)))

                        if can_use_conditional_context:
                            candidate = self._pack_hoisted_scopes(
                                raw, window_start, window_end, [], group, [
                                ], deep_context, declarations, conditional=True
                            )

                    if candidate is None:
                        context_paths = [node.path for node in prefix_scopes +
                                         suffix_scopes] + [scope.path[:-1] for scope in group]
                        static_context = self._find_static_ancestor(
                            context_paths, window_start, declarations, static_paths, aliases)

                        if static_context:
                            candidate = self._pack_hoisted_scopes(
                                raw, window_start, window_end, prefix_scopes, group, suffix_scopes, static_context, declarations
                            )

                    if candidate is None:
                        continue

                    cand_start, cand_end, cand_repl, cand_kind = candidate[:4]
                    changed_bytes = sum(
                        orig != repl for orig, repl in zip(raw[cand_start:cand_end], cand_repl))
                    rank = (0 if cand_kind == "guard" else 1, changed_bytes, cand_end - cand_start)
                    if best_rank is None or rank < best_rank:
                        best_rank = rank
                        chosen_edit = candidate

            if chosen_edit is None and len(group) == 1 and is_range_free(first.start, first.end):
                chosen_edit = self._compact_isolated_scope(raw, first, nodes)

            if chosen_edit is None:
                for end_index in range(repair_index + len(group) - 1, len(repairs)):
                    if repairs[end_index].parent is not first.parent:
                        break

                    if end_index > repair_index and is_range_free(first.start, repairs[end_index].end):
                        candidate_group = repairs[repair_index:end_index + 1]
                        chosen_edit = self._coalesce_scopes(
                            raw, nodes, candidate_group, declarations, static_paths, aliases)
                        if chosen_edit is not None:
                            group = chosen_edit[5]
                            break

            if chosen_edit is None:
                raise UnsupportedScopeError("{}: Not enough space to patch this Scope safely in place".format(
                    self.format_acpi_path(first.path)))

            used_ranges.append((chosen_edit[0], chosen_edit[1]))
            edits.append(chosen_edit)
            repair_index += len(group)

        compact = []
        try:
            for edit in edits:
                separate = compact and self._separate_repeated_scope(
                    raw, compact[-1], edit, nodes_by_start, declarations, aliases)
                if separate:
                    compact[-1:] = separate
                else:
                    compact.append(edit)

            if compact != edits:
                rebased = [group[0] for _, _, _, kind, _,
                           group in compact if kind == "rebase"]
                return compact, self._split_patches(raw, nodes, compact, repairs + rebased)
        except UnsupportedScopeError:
            pass

        return edits, self._split_patches(raw, nodes, edits, repairs)

    def _is_safe_replacement(self, buffer_bytes, target_bytes, find_bytes, replace_bytes):
        if not find_bytes:
            return False

        pos = buffer_bytes.find(find_bytes, 0)
        pattern_length = len(find_bytes)
        found = False

        while pos != -1:
            if target_bytes[pos:pos + pattern_length] != replace_bytes:
                return False

            found = True
            pos = buffer_bytes.find(find_bytes, pos + pattern_length)

        return found

    def _is_safe_patch_pattern(self, raw, current_bytes, target_bytes, find_bytes, replace_bytes):
        if not self._is_safe_replacement(current_bytes, target_bytes, find_bytes, replace_bytes):
            return False

        pos = raw.find(find_bytes, 0)
        pattern_length = len(find_bytes)

        while pos != -1:
            if target_bytes[pos:pos + pattern_length] != replace_bytes:
                return False

            pos = raw.find(find_bytes, pos + pattern_length)

        return True

    def _format_scope_list(self, scopes, base_path):
        leaf_names = [scope.path[-1].decode("ascii") for scope in scopes]
        if len(set(leaf_names)) == len(leaf_names):
            names = leaf_names
        else:
            names = []
            for scope in scopes:
                relative_segments = scope.path[len(
                    base_path):] or scope.path[-1:]
                names.append(".".join(segment.decode("ascii")
                             for segment in relative_segments))

        if len(names) <= 4:
            return ", ".join(names)

        return "{}..{}, {}".format(names[0], names[-1], len(names))

    def _find_matched_scopes(self, buffer_bytes, find_bytes, replace_bytes, repairs):
        diff_start = 0
        for index in range(len(find_bytes)):
            if find_bytes[index] != replace_bytes[index]:
                diff_start = index
                break

        diff_end = len(find_bytes)
        for index in range(len(find_bytes) - 1, -1, -1):
            if find_bytes[index] != replace_bytes[index]:
                diff_end = index + 1
                break

        spans = []
        pos = buffer_bytes.find(find_bytes, 0)
        pattern_length = len(find_bytes)

        while pos != -1:
            spans.append((pos + diff_start, pos + diff_end))
            pos = buffer_bytes.find(find_bytes, pos + pattern_length)

        matched_scopes = []
        for scope in repairs:
            if any(scope.start < span_end and scope.end > span_start for span_start, span_end in spans):
                matched_scopes.append(scope)

        return matched_scopes

    def _patch_comment(self, edit_kind, context, group, matched_scopes):
        if edit_kind == "rebase":
            scopes = matched_scopes or group
            if len(scopes) == 1:
                return "Rebase guarded ACPI Scope for {}".format(self.format_acpi_path(scopes[0].path))

            return "Rebase guarded ACPI Scopes under {} ({})".format(
                self.format_acpi_path(context),
                self._format_scope_list(scopes, context)
            )

        if edit_kind in {"extend_if", "unwrap"}:
            target_scopes = group
        else:
            target_scopes = matched_scopes

        if not target_scopes:
            return "Fix ACPI Scope lookup error under {} ({})".format(
                self.format_acpi_path(context),
                self._format_scope_list(group, context)
            )

        unique_paths = list(dict.fromkeys(
            scope.path for scope in target_scopes))
        if len(unique_paths) == 1:
            return "Fix ACPI Scope lookup error for {}".format(self.format_acpi_path(unique_paths[0]))

        base_path = self._get_common_prefix(
            [scope.path[:-1] for scope in target_scopes]) or context

        return "Fix ACPI Scope lookup error under {} ({})".format(
            self.format_acpi_path(base_path),
            self._format_scope_list(target_scopes, base_path)
        )

    def _split_patches(self, raw, nodes, edits, repairs=()):
        target_buffer = bytearray(raw)
        for edit in edits:
            target_buffer[edit[0]:edit[1]] = edit[2]

        target_bytes = bytes(target_buffer)

        headers_by_start = {
            node.start: node for node in nodes if node.kind in {"Scope", "If"}}
        current_bytes = raw
        patches = []

        def is_safe_window(window_start, window_end, min_length=0):
            if window_end - window_start < min_length:
                return False

            return self._is_safe_patch_pattern(
                raw, current_bytes, target_bytes,
                current_bytes[window_start:window_end],
                target_bytes[window_start:window_end]
            )

        for start, end, _, edit_kind, context, group in edits:
            diff_indices = [index for index in range(
                start, end) if current_bytes[index] != target_bytes[index]]
            if not diff_indices:
                continue

            diff_ranges = []
            for index in diff_indices:
                if not diff_ranges or index - diff_ranges[-1][1] > 16:
                    diff_ranges.append([index, index + 1])
                else:
                    diff_ranges[-1][1] = index + 1

            saved_bytes = current_bytes
            saved_patch_count = len(patches)
            previous_end = start
            split_succeeded = True

            for range_index, (range_start, range_end) in enumerate(diff_ranges):
                remaining_diffs = [index for index in range(
                    range_start, range_end) if current_bytes[index] != target_bytes[index]]
                if not remaining_diffs:
                    previous_end = range_end
                    continue

                patch_start = remaining_diffs[0]
                patch_end = remaining_diffs[-1] + 1
                limit_low = previous_end
                if range_index + 1 < len(diff_ranges):
                    limit_high = diff_ranges[range_index + 1][0]
                else:
                    limit_high = end

                if patch_start - start <= 4 and start >= limit_low:
                    patch_start = start

                header_node = headers_by_start.get(patch_start)
                if header_node is not None:
                    if header_node.kind == "If" and header_node.exec_spans:
                        header_end = header_node.exec_spans[0][1]
                    else:
                        header_end = header_node.body

                    if header_end <= limit_high and (header_node.kind == "If" or
                                                     patch_end <= header_node.start + 1 + header_node.width or
                                                     edit_kind == "guard"):
                        patch_end = max(patch_end, header_end)

                right_cap = min(limit_high, patch_end + 16)
                while not is_safe_window(patch_start, patch_end, min_length=10):
                    if patch_end < right_cap:
                        patch_end += 1
                    elif patch_end < limit_high or patch_start > limit_low:
                        if patch_end < limit_high:
                            patch_end += 1
                        if not is_safe_window(patch_start, patch_end, min_length=10) and patch_start > limit_low:
                            patch_start -= 1
                    else:
                        break

                find_bytes = current_bytes[patch_start:patch_end]
                replace_bytes = target_bytes[patch_start:patch_end]
                if not self._is_safe_patch_pattern(raw, current_bytes, target_bytes, find_bytes, replace_bytes):
                    split_succeeded = False
                    break

                matched_scopes = self._find_matched_scopes(
                    current_bytes, find_bytes, replace_bytes, repairs)
                comment = self._patch_comment(
                    edit_kind, context, group, matched_scopes)
                current_bytes = current_bytes.replace(
                    find_bytes, replace_bytes)
                previous_end = patch_end

                patches.append({
                    "Comment": comment,
                    "Find": find_bytes,
                    "Replace": replace_bytes,
                    "TableSignature": b"DSDT"
                })

            if not split_succeeded:
                current_bytes = saved_bytes
                patches = patches[:saved_patch_count]
                patch_start = start
                patch_end = end
                right_cap = min(len(raw), patch_end + 16)

                while not is_safe_window(patch_start, patch_end):
                    can_expand_right = (patch_end < len(raw) and
                                        current_bytes[patch_end] == target_bytes[patch_end] and
                                        raw[patch_end] == target_bytes[patch_end])
                    can_expand_left = (patch_start > 36 and
                                       current_bytes[patch_start - 1] == target_bytes[patch_start - 1] and
                                       raw[patch_start - 1] == target_bytes[patch_start - 1])

                    if patch_end < right_cap and can_expand_right:
                        patch_end += 1
                    elif can_expand_right or can_expand_left:
                        if can_expand_right:
                            patch_end += 1
                        if not is_safe_window(patch_start, patch_end) and can_expand_left:
                            patch_start -= 1
                    else:
                        raise UnsupportedScopeError(
                            "Could not build a unique Find/Replace patch without affecting other parts of the DSDT")

                find_bytes = current_bytes[patch_start:patch_end]
                replace_bytes = target_bytes[patch_start:patch_end]
                matched_scopes = self._find_matched_scopes(
                    current_bytes, find_bytes, replace_bytes, repairs)
                comment = self._patch_comment(
                    edit_kind, context, group, matched_scopes)
                current_bytes = current_bytes.replace(
                    find_bytes, replace_bytes)

                patches.append({
                    "Comment": comment,
                    "Find": find_bytes,
                    "Replace": replace_bytes,
                    "TableSignature": b"DSDT"
                })

        if current_bytes != target_bytes:
            raise UnsupportedScopeError(
                "Generated patches did not match the expected DSDT result")

        return patches
