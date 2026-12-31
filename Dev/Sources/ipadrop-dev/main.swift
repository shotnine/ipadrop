import Foundation
import IPADropCore

// ipadrop-dev FILE FOLDER [ENTRY]: what the app does with a shared file.
let a = CommandLine.arguments
do {
    switch try Delivery.send(URL(fileURLWithPath: a[1]), to: URL(fileURLWithPath: a[2]), entry: a.count > 3 ? a[3] : nil) {
    case .sent(let name): print("sent \(name)")
    case .choose(let paths): print("choose \(paths.joined(separator: " | "))")
    }
} catch { print("error \(error.localizedDescription)"); exit(1) }
