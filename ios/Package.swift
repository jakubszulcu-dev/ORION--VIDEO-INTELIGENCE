// swift-tools-version: 5.9
import PackageDescription
let package = Package(
    name: "OrionMedia",
    platforms: [.iOS(.v17), .macOS(.v14)],
    products: [.library(name: "OrionMedia", targets: ["OrionMedia"])],
    targets: [.target(name: "OrionMedia"), .testTarget(name: "OrionMediaTests", dependencies: ["OrionMedia"])]
)
