// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "IPADrop",
    platforms: [.iOS(.v17), .macOS(.v14)],
    products: [
        // xtool bundles this library product into the iOS app.
        .library(name: "IPADrop", targets: ["IPADrop"]),
        // Finding and extracting IPAs: also tested on Linux by check.sh.
        .library(name: "IPADropCore", targets: ["IPADropCore"]),
    ],
    // Tandem's archive engine (7-Zip) reads zip, 7z and rar.
    dependencies: [.package(path: "../tandem")],
    targets: [
        .target(name: "IPADropCore", dependencies: [.product(name: "TandemCore", package: "tandem")]),
        .target(name: "IPADrop", dependencies: ["IPADropCore", .product(name: "TandemCore", package: "tandem")]),
    ],
    swiftLanguageModes: [.v5]
)
