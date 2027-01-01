import re
from collections import ChainMap


class UnsupportedScopeError(ValueError):
    pass


class AMLNode:
    def __init__(self, kind, start, end, body, width, name, parent=None, path=(), context=(), fields=(), has_exec=False, exec_spans=None):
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

    def _conditional_scope_dependencies(self, nodes, repairs, paths):
        devices = {}
        for node in nodes:
            if node.kind == "Device" and node.path in paths:
                devices[node.path] = node if node.path not in devices else None

        else_starts = {node.start for node in nodes if node.kind == "Else"}
        pending = set(repairs)
        providers = {}

        for path, device in devices.items():
            if device is None:
                continue

            owner = next((
                ancestor for ancestor in self.iter_ancestors(device)
                if ancestor.kind in self.CONTROL_KINDS or ancestor in pending
            ), None)

            if owner in pending:
                if owner.path in providers and path[:len(owner.path)] == owner.path:
                    providers[path] = providers[owner.path]
            elif owner and owner.kind == "If" and owner.parent is None and \
                    owner.end not in else_starts and not owner.has_exec:
                providers[path] = (owner, path)

        dependencies = {}
        for path, (block, provider) in providers.items():
            dependencies.setdefault(block, {})[path] = provider

        return dependencies

    def _unwrap_conditional_blocks(self, raw, nodes, repairs, ssdts):
        dsdt_paths = {scope.path for scope in repairs}
        ssdt_scopes = {scope.path: scope for _, _,
                       missing in ssdts for scope in missing}
        if not dsdt_paths or not ssdt_scopes:
            return None

        dependencies = self._conditional_scope_dependencies(
            nodes, repairs, dsdt_paths | ssdt_scopes.keys())
        edits = []
        affected = []

        for block, targets in dependencies.items():
            if dsdt_paths.isdisjoint(targets) or len(set(targets.values())) < 2:
                continue

            scopes = [scope for path, scope in ssdt_scopes.items()
                      if path in targets]
            if not scopes or any(scope.path in dsdt_paths for scope in scopes):
                continue

            affected.append(block)
            affected.extend(
                scope for scope in repairs if scope.path in targets)
            header_end = block.exec_spans[0][1]
            comment = "Fix ACPI Scope lookup error {}".format(
                self._scope_description(scopes))
            edits.append((block.start, header_end, b"\xa3" *
                         (header_end - block.start), comment))

        if not edits:
            return None

        try:
            return self._apply_conditions(raw, edits, affected, ssdts)
        except UnsupportedScopeError:
            return None

    def _apply_conditions(self, raw, edits, affected, ssdts):
        patches = self.build_patches(raw, edits)
        updated_raw = self.apply_patches(raw, patches)
        nodes = self.parse_aml(updated_raw)
        remaining = self.find_unavailable_scopes(nodes, defer_missing=True)
        for scope in remaining:
            if self._find_enclosing_scope(scope.start, affected):
                raise UnsupportedScopeError("{}: NoOp exposes an unresolved Scope".format(
                    self.format_acpi_path(scope.path)))

        existing = set()
        for _, table_nodes, _ in ssdts:
            for node in table_nodes:
                if not self.is_deferred(node):
                    existing.update(node.declarations)

        published = set()
        conflicts = set()
        for node in nodes:
            if self.is_deferred(node) or not node.declarations:
                continue

            if not self._find_enclosing_scope(node.start, affected):
                existing.update(node.declarations)
                continue

            for path in node.declarations:
                if path in published:
                    conflicts.add(path)
                published.add(path)

        conflicts.update(published.intersection(existing))
        if conflicts:
            raise UnsupportedScopeError("{}: NoOp would conflict with an existing declaration".format(
                self.format_acpi_path(min(conflicts))))

        return updated_raw, nodes, remaining, patches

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
            working_raw = raw
            nodes = self.parse_aml(raw)
            repairs = self.find_unavailable_scopes(nodes, defer_missing=True)
            ssdts = self._parse_ssdts(raw, nodes, repairs, ssdt_raws)

            patches = []
            unwrapped = self._unwrap_conditional_blocks(
                raw, nodes, repairs, ssdts)
            if unwrapped:
                working_raw, nodes, repairs, patches = unwrapped
                ssdts = self._parse_ssdts(
                    working_raw, nodes, repairs, ssdt_raws)

            if repairs:
                blocks = self._get_device_conditions(nodes, repairs)
                if blocks:
                    edits = []
                    affected = list(blocks)
                    for block, scopes in blocks.items():
                        end = block.exec_spans[0][1]
                        comment = "NoOp If at 0x{:X} {}".format(
                            block.start, self._scope_description(scopes))
                        edits.append((block.start, end, b"\xa3" *
                                     (end - block.start), comment))
                        affected.extend(scopes)

                    working_raw, nodes, repairs, enabled = self._apply_conditions(
                        working_raw, edits, affected, ssdts)
                    patches.extend(enabled)

            edits = self._separate_module_blocks(working_raw, nodes, repairs)
            if repairs:
                edits.extend(self._disable_scopes(
                    working_raw, nodes, repairs, ssdts))
            if edits:
                patches.extend(self.build_patches(working_raw, edits))

            if patches:
                updated_nodes = self.parse_aml(
                    self.apply_patches(raw, patches))
                missing = self.find_unavailable_scopes(
                    updated_nodes, defer_missing=True)
                if missing:
                    raise UnsupportedScopeError("{}: Unresolved ACPI Scope after patching".format(
                        self.format_acpi_path(missing[0].path)))
        except RecursionError as error:
            raise UnsupportedScopeError(
                "ACPI table nesting is too deep to process safely") from error

        return patches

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

    def parse_pci_path(self, pci_path):
        if not isinstance(pci_path, str):
            return

        root, *devices = pci_path.split("/")
        root_uid = re.fullmatch(r"PciRoot\((0x[0-9a-fA-F]+)\)", root)
        if not root_uid or not devices or len(devices) > 255:
            return

        addresses = [int(root_uid.group(1), 16)]
        for device in devices:
            match = re.fullmatch(
                r"Pci\((0x[0-9a-fA-F]+),(0x[0-9a-fA-F]+)\)", device)
            if not match:
                return

            device_number, function_number = [
                int(value, 16) for value in match.groups()]
            if device_number > 31 or function_number > 7:
                return

            addresses.append((device_number << 16) | function_number)

        return tuple(addresses)

    def get_pci_devices(self, tables):
        namespace = {}
        devices = set()
        roots = set()
        addresses = []
        conditional = {}
        uids = {}
        names = {}

        for raw in tables:
            for node in self.parse_aml(raw, namespace):
                for declaration in node.declarations:
                    names.setdefault(
                        declaration[:-1], set()).add(declaration[-1].decode("ascii"))

                if not node.deferred:
                    self._declare(namespace, node, raw)
                    if node.kind == "Device":
                        devices.add(node.path)

                if node.kind not in ("Name", "Method") or not node.path:
                    continue

                path, key = node.path[:-1], node.path[-1]
                if key not in (b"_HID", b"_CID", b"_ADR", b"_UID"):
                    continue

                value = raw[node.body:node.end]
                if key in (b"_HID", b"_CID") and not node.deferred and value in (
                    b"\x0c\x41\xd0\x0a\x03", b"\x0c\x41\xd0\x0a\x08",
                    b"\x0dPNP0A03\0", b"\x0dPNP0A08\0", b"\x0dACPI0016\0"
                ):
                    roots.add(path)
                elif key in (b"_ADR", b"_UID"):
                    number = None
                    if node.kind == "Name" and value[0] in self.SCALAR_OPCODE_SIZES and value[0] != 0xFF:
                        number = value[0] if len(
                            value) == 1 else int.from_bytes(value[1:], "little")

                    if key == b"_UID":
                        uids[path] = None if node.deferred else number
                    else:
                        addresses.append((path, number, node.deferred))
                        if node.deferred and number is not None:
                            key = (path[:-1], number)
                            owner = node.parent
                            if owner.kind == "Device" and owner.path == path:
                                conditional.setdefault(key, set()).add(path)
                            else:
                                conditional.setdefault(key, set()).add(None)

        children = {}
        for path, address, deferred in addresses:
            candidates = children.setdefault((path[:-1], address), set())
            if not deferred and path in devices:
                candidates.add(path)

        for path in roots & devices:
            children.setdefault(((), uids.get(path, 0)), set()).add(path)

        parents = {parent for parent, _ in children}
        guards = {}
        for key, paths in conditional.items():
            leaves = paths - parents
            if not children[key] and None not in paths and not paths & devices and len(leaves) == 1:
                guards[key] = (leaves.pop(), sorted(paths & parents))

        dynamic = {
            path for path, address, deferred in addresses
            if address is None and not deferred and path in devices
        }

        return {
            key: next(iter(paths)) if len(paths) == 1 else None
            for key, paths in children.items()
        }, names, guards, dynamic

    def resolve_pci_paths(self, tables, targets, system_devices):
        children, names, conditional, dynamic = self.get_pci_devices(tables)
        roots = {
            device for (parent, uid), device in children.items()
            if not parent and uid is not None and device
        }

        pci_to_acpi = {}
        acpi_to_pci = {}
        for device_props in system_devices:
            if device_props.get("Bus Type") != "PCI" or not device_props.get("ACPI Path"):
                continue

            pci_addresses = self.parse_pci_path(device_props.get("PCI Path"))
            if pci_addresses:
                bridge = tuple(part.ljust(4, "_").encode()
                               for part in device_props["ACPI Path"].lstrip("\\").split("."))
                pci_to_acpi.setdefault(pci_addresses, set()).add(bridge)
                acpi_to_pci.setdefault(bridge, set()).add(pci_addresses)

        bridges = {}
        for pci_path, device_name in sorted(targets.items()):
            pci_addresses = self.parse_pci_path(pci_path)
            if not pci_addresses:
                print("Invalid PCI path: {}".format(pci_path))
                continue

            uid, *addresses = pci_addresses
            parent = children.get(((), uid))
            for depth in range(len(addresses) - 1, 0, -1):
                candidates = pci_to_acpi.get(pci_addresses[:depth + 1])
                if not candidates:
                    continue

                bridge = next(iter(candidates))
                if len(candidates) != 1 or len(acpi_to_pci[bridge]) != 1:
                    parent = None
                    break

                root = bridge[:-depth]
                if root not in roots or (((), uid) in children and root != parent):
                    continue

                for index, address in enumerate(addresses[:depth]):
                    child = bridge[:len(root) + index + 1]
                    key = (child[:-1], address)
                    if key not in children and child in dynamic:
                        continue
                    if children.get(key) != child:
                        break
                else:
                    parent = bridge
                    addresses = addresses[depth:]
                    break

            if not parent:
                print("Missing or ambiguous PCI mapping for {}".format(pci_path))
                continue

            for index, address in enumerate(addresses):
                key = (parent, address)
                if key in conditional:
                    if index != len(addresses) - 2:
                        print("Unresolved conditional PCI path: {}".format(pci_path))
                        break
                elif key in children:
                    parent = children[parent, address]
                    if not parent:
                        print(
                            "Conditional or ambiguous ACPI device for {}".format(pci_path))
                        break
                    continue

                if (parent, None) in children:
                    print("Dynamic ACPI address under {} for {}".format(
                        self.format_acpi_path(parent), pci_path))
                    break

                branch = bridges.setdefault(parent, {})
                for adr in addresses[index:-1]:
                    _, branch = branch.setdefault(adr, ("BRG0", {}))
                branch.setdefault(addresses[-1], (device_name, {}))
                break

        return bridges, names, conditional

    def _parse_ssdts(self, raw, nodes, repairs, ssdt_raws):
        if not repairs or not ssdt_raws:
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

    def parse_pkg_length(self, raw, offset, limit):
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

        while offset < end:
            opcode = raw[offset]

            if opcode == 0x00:
                width = self._parse_bit_width(raw, offset + 1, end)
                offset += 1 + width
            elif opcode in {0x01, 0x03}:
                offset += 3 if opcode == 0x01 else 4
            elif opcode == 0x02:
                if offset + 1 >= end:
                    raise UnsupportedScopeError(
                        "Unexpected end of AML table in ConnectField entry")
                if raw[offset + 1] == 0x11:
                    offset, _ = self.parse_pkg_length(raw, offset + 2, end)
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

        return tuple(fields)

    def parse_aml(self, raw, namespace=None):
        if len(raw) < 36 or raw[:4] not in {b"DSDT", b"SSDT"} or \
                int.from_bytes(raw[4:8], "little") != len(raw) or sum(raw) % 256:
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
                pkg_end, _ = self.parse_pkg_length(raw, offset + 1, limit)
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

                    arity = raw[next_offset +
                                1] if raw[next_offset] == 0x08 else 0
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
                    end, width = self.parse_pkg_length(raw, offset + 1, limit)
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
                    end, width = self.parse_pkg_length(raw, offset + 1, limit)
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
                    end, width = self.parse_pkg_length(raw, offset + 1, limit)
                    body = offset + 1 + width

                    node = AMLNode(kind, offset, end, body, width, None)
                    add_node(node)

                    # A constant-false package is unreachable, except for compiler-generated Externals.
                    if kind == "If" and raw.startswith(b"\x00", body, end):
                        if raw.startswith(b"\x15", body + 1, end):
                            walk_control(node)
                    elif deferred:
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
                        end, width = self.parse_pkg_length(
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
                        end, width = self.parse_pkg_length(
                            raw, offset + 2, limit)
                        body = offset + 2 + width

                        node = AMLNode(field_kind, offset,
                                       end, body, width, None)
                        node.fields = self._parse_field_list(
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

    def encode_pkg_length(self, total_length, width=None):
        limits = (1 << 6, 1 << 12, 1 << 20, 1 << 28)
        if width is None:
            width = next((i for i, limit in enumerate(
                limits, 1) if total_length < limit), 4)

        if not width <= total_length < limits[width - 1]:
            raise UnsupportedScopeError(
                "Updated package length does not fit in the existing AML size field")

        if width == 1:
            return bytes([total_length])

        lead_byte = ((width - 1) << 6) | (total_length & 0x0F)
        return bytes([lead_byte]) + (total_length >> 4).to_bytes(width - 1, "little")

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

    def _get_common_prefix(self, paths):
        prefix = paths[0]
        for path in paths[1:]:
            shared_len = 0
            while shared_len < len(prefix) and shared_len < len(path) and prefix[shared_len] == path[shared_len]:
                shared_len += 1
            prefix = prefix[:shared_len]

        return prefix

    def _get_guarded_scope(self, raw, block, nodes_by_start):
        if not block or block.kind != "If" or block.parent is not None or block.has_exec or len(block.exec_spans) != 1:
            return None

        predicate_end = block.exec_spans[0][1]
        start = predicate_end
        while start < block.end and raw[start] == 0xA3:
            start += 1

        scope = nodes_by_start.get(start)
        if not scope or scope.kind != "Scope" or scope.parent is not block or scope.end != block.end or not scope.path:
            return None

        target = b"\\" + self._encode_name_path(scope.path)
        if raw[block.body:predicate_end] != b"\x5b\x12" + target + b"\x00":
            return None

        return scope

    def _separate_module_blocks(self, raw, nodes, repairs):
        nodes_by_start = {node.start: node for node in nodes}
        edits = []
        devices = set()

        for node in nodes:
            if self.is_deferred(node):
                continue

            if self._find_enclosing_scope(node.start, repairs):
                continue

            if node.kind == "Device":
                devices.add(node.path)
                continue

            if node.kind not in self.MODULE_CONTROL_KINDS or not node.context:
                continue

            block = nodes_by_start.get(node.end)
            scope = self._get_guarded_scope(raw, block, nodes_by_start)
            if not scope or len(scope.path) < 2 or scope.name != (False, 0, scope.path):
                continue

            if scope.start > block.exec_spans[0][1]:
                predicate = raw[block.body:scope.start - 1]
            elif scope.path in devices:
                predicate = b"\x5b\x12" + \
                    self._encode_name_path(scope.path) + b"\x00"
            else:
                continue

            length = self.encode_pkg_length(
                block.end - block.start - 2, block.width)
            header = b"\xa3\xa0" + length + predicate
            comment = "Rebase guarded ACPI Scope for {}".format(
                self.format_acpi_path(scope.path))
            edits.append((block.start, scope.start, header, comment))

        return edits

    def _get_device_conditions(self, nodes, repairs):
        devices = {}
        static_paths = self.PREDEFINED_PATHS | {()}
        else_starts = {node.start for node in nodes if node.kind == "Else"}
        for node in nodes:
            if self._find_enclosing_scope(node.start, repairs):
                continue

            if not self.is_deferred(node):
                self._add_known_paths(static_paths, node.declarations)
            elif node.kind == "Device":
                # Do not force an entire conditional bus into the namespace for one child.
                if node.path in devices or node.path[:-1] not in static_paths:
                    devices[node.path] = None
                else:
                    devices[node.path] = node

        blocks = {}
        for scope in repairs:
            device = devices.get(scope.path)
            if not device or device.start >= scope.start:
                continue

            # ACPICA 20160930 skips bare Stores exposed by removing their If.
            controls = [node for node in self.iter_ancestors(
                device) if node.kind in self.CONTROL_KINDS]
            if any(node.kind != "If" or node.has_exec or node.end in else_starts for node in controls):
                continue

            for block in controls:
                blocks.setdefault(block, []).append(scope)

        return blocks

    def _disable_scopes(self, raw, nodes, disabled, ssdts):
        self._check_disabled_scopes(raw, nodes, disabled, ssdts)
        edits = []
        block_ends = {
            node.end for node in nodes if node.kind in self.MODULE_CONTROL_KINDS}
        block_ends.update(scope.end for scope in disabled)

        index = 0
        while index < len(disabled):
            scope = disabled[index]
            index += 1
            comment = "Disable ACPI Scope at 0x{:X} for {}".format(
                scope.start, self.format_acpi_path(scope.path))

            guard = b""
            following = disabled[index] if index < len(disabled) else None
            if following and scope.end == following.start and scope.parent is following.parent:
                # ACPICA 20160930 resolves unrooted multi-segment names before CondRefOf.
                name = b"\\" + self._encode_name_path(following.path)
                separator = b"\xa3" if scope.start in block_ends else b""
                length = self.encode_pkg_length(
                    following.end - scope.start - len(separator) - 1)
                header = separator + b"\xa0" + length + b"\x5b\x12" + name + b"\x00"
                if len(header) + scope.width + 2 <= scope.body - scope.start:
                    guard = header
                    index += 1
                    comment += " and guard {}".format(
                        self.format_acpi_path(following.path))

            if not guard and (scope.width == 1 or scope.body == scope.end):
                end = scope.end
                replacement = b"\xa3" * (end - scope.start)
            else:
                # Fit the guard and If (Zero) in the first header without moving either body.
                end = scope.body
                prefix = guard or b"\xa3"
                length = self.encode_pkg_length(
                    scope.end - scope.start - len(prefix) - 1, scope.width)
                replacement = (prefix + b"\xa0" + length +
                               b"\x00").ljust(end - scope.start, b"\xa3")

            edits.append((scope.start, end, replacement, comment))

        return edits

    def _check_disabled_scopes(self, raw, nodes, disabled, ssdts):
        removed = set()
        for node in nodes:
            scope = self._find_enclosing_scope(node.start, disabled)
            if not scope:
                continue

            if node.has_exec or any(path[:len(scope.path)] != scope.path for path in node.declarations):
                raise UnsupportedScopeError("{}: Cannot disable a Scope with side effects".format(
                    self.format_acpi_path(scope.path)))
            removed.update(node.declarations)

        for data, table_nodes, _ in [(raw, nodes, None)] + ssdts:
            for node in table_nodes:
                if self.is_deferred(node) or (table_nodes is nodes and self._find_enclosing_scope(node.start, disabled)):
                    continue

                paths = [node.path]
                if node.kind == "Alias" or (node.kind == "Name" and data[node.body] not in self.LITERAL_OPCODES):
                    start = node.start + 1 if node.kind == "Alias" else node.body
                    if data[start] in b"\\^./" or self.NAME_SEGMENT_RE.match(data, start):
                        name, _ = self._parse_name_string(
                            data, start, node.end)
                        paths.extend(self._get_lookup_paths(
                            node.context, name))

                for path in paths:
                    if any(path[:i] in removed for i in range(1, len(path) + 1)):
                        raise UnsupportedScopeError("{}: Another declaration requires this object at load time".format(
                            self.format_acpi_path(path)))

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

    def _scope_description(self, scopes):
        if len(scopes) == 1:
            return "for {}".format(self.format_acpi_path(scopes[0].path))

        base_path = self._get_common_prefix(
            [scope.path[:-1] for scope in scopes])

        return "under {} ({})".format(
            self.format_acpi_path(base_path),
            self._format_scope_list(scopes, base_path)
        )

    def build_patches(self, raw, edits, other_tables=()):
        patches = []
        current = raw
        previous_end = 36
        matches = [t for t in other_tables if t[:4] == raw[:4] and t[16:24] == raw[16:24] and len(t) == len(raw)]

        for start, end, replacement, comment in sorted(edits):
            if not previous_end <= start < end <= len(raw) or len(replacement) != end - start:
                raise UnsupportedScopeError("Invalid ACPI patch range")

            previous_end = end
            left, right = start, end
            while current.find(current[left:right]) != current.rfind(current[left:right]):
                if left == 36 and right == len(raw):
                    raise UnsupportedScopeError(
                        "Cannot uniquely match ACPI patch")
                left = max(36, left - 1)
                right = min(len(raw), right + 1)

            patch = {
                "Comment": comment,
                "Find": current[left:right],
                "Replace": current[left:start] + replacement + current[end:right],
                "TableSignature": raw[:4]
            }
            if raw[:4] == b"SSDT":
                if any(patch["Find"] in other for other in matches):
                    continue
                patch.update({"OemTableId": raw[16:24], "TableLength": len(raw), "Count": 1})
            patches.append(patch)
            current = current[:start] + replacement + current[end:]

        if self.apply_patches(raw, patches)[36:] != current[36:]:
            raise UnsupportedScopeError(
                "Generated patches did not match the expected ACPI result")

        return patches
