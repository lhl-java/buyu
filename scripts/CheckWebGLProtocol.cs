// Compare real protoc output to the WebGL version using the shipped Protobuf DLL.
using System;
using System.Collections;
using System.Linq;
using Google.Protobuf;
using Google.Protobuf.Reflection;
using BuyuClient.Proto.Fishing;

static object Sample(FieldDescriptor field) => field.FieldType switch
{
    FieldType.Bool => true,
    FieldType.Int32 or FieldType.SInt32 or FieldType.SFixed32 => -23456,
    FieldType.UInt32 or FieldType.Fixed32 => uint.MaxValue,
    FieldType.Int64 or FieldType.SInt64 or FieldType.SFixed64 => long.MinValue + 13,
    FieldType.UInt64 or FieldType.Fixed64 => ulong.MaxValue - 3,
    FieldType.String => "仙港 🤝 \"test\"\n",
    FieldType.Float => 0.125f,
    FieldType.Double => -3.25,
    FieldType.Bytes => ByteString.CopyFrom(1, 2, 3),
    FieldType.Enum => Enum.ToObject(field.EnumType.ClrType, field.EnumType.Values.Last().Number),
    FieldType.Message => Populate(field.MessageType),
    _ => throw new NotSupportedException(field.FullName)
};

static IMessage Populate(MessageDescriptor schema)
{
    var msg = (IMessage)Activator.CreateInstance(schema.ClrType);
    foreach (var field in schema.Fields.InFieldNumberOrder())
    {
        if (field.IsRepeated)
            ((IList)field.Accessor.GetValue(msg)).Add(Sample(field));
        else
            field.Accessor.SetValue(msg, Sample(field));
    }
    return msg;
}

int tested = 0;
foreach (var schema in FishingReflection.Descriptor.MessageTypes)
{
    var web = typeof(WebGL.Fishing.JoinSeaRequest).Assembly.GetType("WebGL.Fishing." + schema.Name, true);
    var wireName = web.GetNestedType("Descriptor").GetField("FullName").GetRawConstantValue();
    if (!schema.FullName.Equals(wireName)) throw new Exception(schema.FullName + " routing changed");
    var parser = (MessageParser)web.GetProperty("Parser").GetValue(null);
    var sample = Populate(schema).ToByteArray();
    // Append an unknown field to test forwards compatibility with server updates.
    foreach (var payload in new[] { Array.Empty<byte>(), sample, sample.Concat(new byte[] { 0xf8, 0x7f, 1 }).ToArray() })
    {
        var webMsg = parser.ParseFrom(payload);
        var output = webMsg.ToByteArray();
        if (!payload.SequenceEqual(output) || !schema.Parser.ParseFrom(output).Equals(schema.Parser.ParseFrom(payload)))
            throw new Exception(schema.FullName + " wire format changed");
        tested++;
    }
}
Console.WriteLine($"{tested} protobuf round trips passed, including empty, populated and unknown fields.");
