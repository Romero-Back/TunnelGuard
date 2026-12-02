import Foundation

struct ProtectionReport: Encodable {
    let appVersion: String
    let appBuild: String
    let macOSVersion: String
    let createdAt: Date
    let lastNetworkCheckAt: Date?
    let routeIPv4: Bool?
    let routeIPv6: Bool?
    let filter: NetworkObservation.Filter
    let filterConfigured: Bool
    let filterStalled: Bool
    let desktopGate: DesktopGateState
    let emergencyPaused: Bool?
    let desktopActive: Bool
    let codeActive: Bool?
    let networkCheck: String
    let lastErrorCode: DesktopError?

    func encoded() throws -> Data {
        let encoder = JSONEncoder()
        encoder.dateEncodingStrategy = .iso8601
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        return try encoder.encode(self)
    }
}
