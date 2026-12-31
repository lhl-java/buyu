"""Keep protoc's binary codec, omitting unused JSON and descriptors in the staged WebGL player."""
import base64
import re
from pathlib import Path

PROTO = Path(__file__).resolve().parents[1] / "buyu-fishing-server/proto/fishing/fishing.proto"
GENERATED = "Assets/Scripts/Proto/Generated/Fishing/Fishing.cs"


def binary_source(source, schema):
    # Only support the single, flat schema used by the game. Refuse generator changes
    # instead of silently guessing a package, message name or descriptor index.
    package = re.findall(r"^package\s+([\w.]+);", schema, re.M)
    names = re.findall(r"^message\s+(\w+)\s*\{", schema, re.M)
    start = source.index("  /// <summary>Holder for reflection information")
    end = source.index("  #region Enums", start)
    table = source[start:end]
    encoded = re.findall(r'"([A-Za-z0-9+/=]+)"', table.split("FileDescriptor.FromGeneratedCode")[0])
    data = base64.b64decode("".join(encoded), validate=True)
    prefix = b"\x0a\x15fishing/fishing.proto\x12\x07fishing"
    classes = re.findall(r"public sealed partial class (\w+) : pb::IMessage<\1>", source)
    if package != ["fishing"] or not data.startswith(prefix) or not names or classes != names:
        raise ValueError("WebGL wire names do not match the fishing schema")
    text = source[:start] + source[end:]
    # SendRoomMessage uses X.Descriptor.FullName. Keep that call site strongly
    # typed but resolve to a constant, without constructing the reflection graph.
    pattern = (r"public static pbr::MessageDescriptor Descriptor \{\s+"
               r"get \{ return global::BuyuClient\.Proto\.Fishing\.FishingReflection"
               r"\.Descriptor\.MessageTypes\[(\d+)\]; \}\s+\}")
    indices = [int(i) for i in re.findall(pattern, text)]
    explicit = "get { return Descriptor; }"
    diagnostic = "return pb::JsonFormatter.ToDiagnosticString(this);"
    if (indices != list(range(len(names))) or text.count(explicit) != len(names)
            or text.count(diagnostic) != len(names)):
        raise ValueError("unrecognized protoc output for WebGL")
    text = re.sub(pattern, lambda m: 'public static class Descriptor { public const string FullName = "fishing.'
                  + names[int(m[1])] + '"; }', text)
    text = text.replace(explicit, 'get { throw new global::System.NotSupportedException("Binary protobuf only"); }')
    return text.replace(diagnostic, "return Descriptor.FullName;")


def prepare_binary_protocol(client):
    if client.resolve() == (PROTO.parents[3] / "buyu-client").resolve():
        raise ValueError("binary protocol staging requires an isolated project")
    generated = client / GENERATED
    for path in (client / "Assets/Scripts").rglob("*.cs"):
        if path == generated:
            continue
        if re.search(r"\.Descriptor\b(?!\.FullName\b)|\b(FishingReflection|JsonFormatter|JsonParser|ToDiagnosticString)\b",
                     path.read_text("utf-8-sig")):
            raise ValueError(f"review reflection usage before stripping: {path.name}")
    text = binary_source(generated.read_text("utf-8-sig"), PROTO.read_text("utf-8-sig"))
    generated.write_bytes(text.encode())
