$ErrorActionPreference = 'Stop'
if ((git -C upstream rev-parse HEAD) -ne '4dc8fa3b93f8a1d305fc51bd9e1a21b8e058c457') { throw 'Wrong upstream revision' }
$dir = 'upstream/crates/serialloom-core/examples'
New-Item -Force -ItemType Directory $dir | Out-Null
Copy-Item scripts/probe.rs "$dir/gateway_probe.rs"
rustup toolchain install 1.95.0 --profile minimal
if ($LASTEXITCODE) { throw 'Toolchain failed' }
cargo +1.95.0 build --manifest-path upstream/Cargo.toml --locked -p serialloom-core --example gateway_probe
if ($LASTEXITCODE) { throw 'Build failed' }
