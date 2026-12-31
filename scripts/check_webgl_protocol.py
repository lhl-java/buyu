"""Run standalone compatibility checks against the unmodified Unity protobuf plugin."""
import shutil
import subprocess
import tempfile
from pathlib import Path

from webgl_protocol import GENERATED, PROTO, binary_source

ROOT = Path(__file__).resolve().parents[1]
CLIENT = ROOT / "buyu-client"


def main():
    schema = PROTO.read_text("utf-8-sig")
    reference = (CLIENT / GENERATED).read_text("utf-8-sig")
    staged = binary_source(reference, schema)
    for changed in (schema.replace("package fishing;", "package other;"),
                    schema.replace("message JoinSeaRequest", "message JoinSeaRequest2")):
        try:
            binary_source(reference, changed)
        except ValueError:
            continue
        raise AssertionError("wire name drift was not rejected")

    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp)
        (dest / "NuGet.config").write_text(
            "<configuration><fallbackPackageFolders><clear /></fallbackPackageFolders></configuration>", "utf8")
        sdk = int(subprocess.check_output(["dotnet", "--version"], text=True).split(".")[0])
        (dest / "Check.csproj").write_text(f"""<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Exe</OutputType>
    <TargetFramework>net{sdk}.0</TargetFramework>
    <NuGetAudit>false</NuGetAudit>
  </PropertyGroup>
  <ItemGroup>
    <Reference Include="Google.Protobuf"><HintPath>Google.Protobuf.dll</HintPath></Reference>
  </ItemGroup>
</Project>""", "utf8")
        shutil.copyfile(CLIENT / "Assets/Plugins/Google.Protobuf.dll", dest / "Google.Protobuf.dll")
        shutil.copyfile(Path(__file__).with_name("CheckWebGLProtocol.cs"), dest / "Program.cs")
        (dest / "Reference.cs").write_text(reference, "utf8")
        (dest / "Player.cs").write_text(staged.replace("BuyuClient.Proto.Fishing", "WebGL.Fishing"), "utf8")
        subprocess.run(["dotnet", "run", "--project", "Check.csproj"], cwd=dest, check=True)


if __name__ == "__main__":
    main()
