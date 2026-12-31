// swift-tools-version: 6.0
// Command-line front end to IPADropCore, used by check.sh.
import PackageDescription

let package = Package(
    name: "ipadrop-dev",
    platforms: [.macOS(.v14)],
    dependencies: [.package(path: "..")],
    targets: [.executableTarget(name: "ipadrop-dev", dependencies: [.product(name: "IPADropCore", package: "ipadrop")])],
    swiftLanguageModes: [.v5]
)
