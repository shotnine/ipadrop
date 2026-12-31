import Foundation
import IPADropCore

// ipadrop-dev FILE FOLDER [ENTRY|-] [PASSWORD]: what the app does with a shared file.
let a = CommandLine.arguments
do {
    switch try Delivery.send(URL(fileURLWithPath: a[1]), to: URL(fileURLWithPath: a[2]), entry: a.count > 3 && a[3] != "-" ? a[3] : nil, password: a.count > 4 ? a[4] : nil) {
    case .sent(let name): print("sent \(name)")
    case .password(let wrong): print(wrong ? "wrong password" : "needs password")
    case .choose(let paths): print("choose \(paths.joined(separator: " | "))")
    }
} catch { print("error \(error.localizedDescription)"); exit(1) }
