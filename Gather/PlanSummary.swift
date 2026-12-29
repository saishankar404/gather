import SwiftUI

private let ink = Color(0x17181c)
private let muted = Color(0x55565c)
private let sand = Color(0xebe7de)
private let blue = Color(0x55b1fb)

struct PlanCancelStyle: ButtonStyle {
    func makeBody(configuration:Configuration) -> some View {
        configuration.label.font(type(13,true)).foregroundStyle(ink)
            .padding(.horizontal,16).frame(height:34)
            .background(configuration.isPressed ? Color(0xdad5c9):sand,in:RoundedRectangle(cornerRadius:8))
    }
}

// Pixel outlines from the plan artwork, on a 24-point design grid.
private enum PlanIcon: CaseIterable, View {
    case storage, copies, dates, locations, folder

    private var blocks: [CGRect] {
        func box(_ x:Int,_ y:Int,_ w:Int,_ h:Int) -> CGRect { CGRect(x:x,y:y,width:w,height:h) }
        switch self {
        case .folder:
            return [box(4,4,6,2),box(10,6,10,2),box(2,6,2,12),box(20,8,2,10),box(4,18,16,2)]
        case .storage:
            return [box(4,2,14,2),box(18,4,2,2),box(20,6,2,14),box(2,4,2,16),box(4,20,16,2),
                    box(6,6,6,4),box(6,14,2,6),box(8,12,8,2),box(16,14,2,6)]
        case .copies:
            return [box(4,2,12,2),box(2,4,2,12),box(4,16,2,2),box(16,4,2,2),box(8,6,12,2),
                    box(6,8,2,12),box(20,8,2,12),box(8,20,12,2),box(11,11,2,2),box(15,11,2,2),
                    box(13,13,2,2),box(11,15,2,2),box(15,15,2,2)]
        case .dates:
            return [box(7,2,2,2),box(15,2,2,2),box(5,4,14,2),box(3,6,2,14),box(19,6,2,14),
                    box(5,8,14,2),box(5,20,14,2)]
        case .locations:
            return [box(2,6,2,16),box(4,4,2,2),box(6,2,4,2),box(8,4,2,14),box(10,4,2,2),
                    box(12,6,4,2),box(14,8,2,12),box(16,4,2,2),box(18,2,4,2),box(20,4,2,14),
                    box(18,18,2,2),box(14,20,4,2),box(12,18,2,2),box(10,16,2,2),box(6,18,2,2),box(4,20,2,2)]
        }
    }

    var body: some View {
        Canvas { context,_ in
            context.scaleBy(x:0.75,y:0.75)
            var path = Path()
            path.addRects(blocks)
            context.fill(path,with:.foreground)
        }.frame(width:18,height:18).accessibilityHidden(true)
    }
}

private enum Portion { case unique, copies }

private struct PlanChart: View {
    let unique:Int
    let copies:Int
    let highlight:Portion?
    @Environment(\.accessibilityReduceMotion) private var reduced
    @Environment(\.scenePhase) private var phase

    var body: some View {
        let count = Int((252 * Double(unique) / Double(max(1,unique+copies))).rounded())
        TimelineView(.animation(minimumInterval:0.08,paused:reduced || phase != .active)) { clock in
            let tick = reduced ? 0 : Int(clock.date.timeIntervalSinceReferenceDate / 0.08)
            Canvas { context,_ in
                for i in 0..<252 {
                    let col = i/6, row = i%6
                    let color = tile(col,row,tick,i<count)
                    context.fill(Path(CGRect(x:col*16,y:row*16,width:16,height:16)),with:.color(color))
                }
            }
        }
        .frame(width:672,height:96).clipShape(RoundedRectangle(cornerRadius:8))
        .accessibilityHidden(true)
    }

    private func tile(_ col:Int,_ row:Int,_ tick:Int,_ included:Bool) -> Color {
        let seed = (col*37 + row*61)%97
        let step = included ? (tick+seed)/9 * (seed%3+1) : 0
        let odd = (col*7 + row*5 + step)%11 < 4
        if !included {
            if highlight == .unique { return Color(0xe3dfd6) }
            if highlight == .copies { return Color(odd ? 0x9d9484:0xaaa396) }
            return Color(odd ? 0xb5ad9e:0xc8c2b6)
        }
        if highlight == .copies { return Color(0xb9dcfb) }
        let band = (tick*7 + 520 - col*10 - row*5)%130
        if band < 20 { return Color(0xa9d6fd) }
        if band < 40 { return Color(0x7dc3fc) }
        if highlight == .unique { return Color(0x2f9bf5) }
        return odd ? Color(0x3292f0):blue
    }
}

struct PlanSummary: View {
    let stats:Event
    let destination:String
    @State private var open:PlanIcon?
    @State private var hovered:PlanIcon?
    @State private var highlight:Portion?
    @FocusState private var focused:Portion?
    @Environment(\.accessibilityReduceMotion) private var reduced

    private func metric(_ portion:Portion,_ count:Int,_ label:String) -> some View {
        HStack(alignment:.firstTextBaseline,spacing:6) {
            Rectangle().fill(portion == .unique ? blue:Color(0xaaa396))
                .frame(width:8,height:8).alignmentGuide(.firstTextBaseline) { _ in 12 }
            Text(count.formatted()).font(type(28,true)).tracking(-0.55)
            Text(label).font(type(13))
        }
        .lineLimit(1).minimumScaleFactor(0.65).padding(.horizontal,10).frame(height:44)
        .background((highlight ?? focused) == portion ? sand:.clear,in:RoundedRectangle(cornerRadius:10))
        .contentShape(Rectangle()).onHover { inside in highlight = inside ? portion:nil }
        .focusable().focused($focused,equals:portion)
        .accessibilityElement(children:.combine)
    }

    private func detail(_ item:PlanIcon) -> String {
        switch item {
        case .storage: return "\(gb(stats.needed)) needed to build, \(gb(stats.free)) free at destination."
        case .copies: return "\(gb(stats.skipped)) left out. Your originals stay put."
        case .dates: return "Missing dates are filled in when a reliable date is available."
        case .locations: return stats.gps == true ? "Missing locations are added where possible. Existing locations stay intact." : "Only existing locations are kept."
        case .folder: return destination
        }
    }

    private func tab(_ icon:PlanIcon,_ title:String) -> some View {
        let selected = open == icon
        return Button {
            withAnimation(reduced ? nil:.spring(duration:0.4,bounce:0.18)) { open = selected ? nil:icon }
        } label: {
            HStack(spacing:7) { icon; Text(title).font(type(12)) }
                .foregroundStyle(selected || hovered == icon ? ink:muted)
                .frame(maxWidth:.infinity).frame(height:36)
                .background(selected ? blue:hovered == icon ? Field.planPaper:.clear,in:RoundedRectangle(cornerRadius:4))
                .contentShape(Rectangle())
        }.buttonStyle(.plain).onHover { inside in hovered = inside ? icon:nil }
        .accessibilityLabel(detail(icon)).accessibilityValue(selected ? "Expanded":"Collapsed")
    }

    var body: some View {
        let unique = stats.unique ?? 0, copies = stats.duplicates ?? 0
        let unmatched = stats.unmatched ?? 0, other = stats.other ?? 0
        let folder = URL(fileURLWithPath:destination).lastPathComponent
        ZStack(alignment:.topLeading) {
            HStack {
                Text("Here’s the plan.").font(type(32,true)).tracking(-0.64).fixedSize()
                Spacer(minLength:24)
                HStack(spacing:8) {
                    PlanIcon.folder
                    Text(folder.isEmpty ? destination:folder).font(type(13,true)).lineLimit(1).truncationMode(.middle)
                }.help(destination)
            }.frame(width:672,height:44).at(24,48)
            HStack(spacing:30) {
                metric(.unique,unique,unique == 1 ? "unique file":"unique files")
                metric(.copies,copies,copies == 1 ? "duplicate skipped":"duplicates skipped")
            }.frame(maxWidth:692,alignment:.leading).at(14,108,1)
            PlanChart(unique:unique,copies:copies,highlight:highlight ?? focused).at(24,164,2)
            VStack(spacing:0) {
                HStack(spacing:4) {
                    tab(.storage,gb(stats.needed))
                    tab(.copies,gb(stats.skipped))
                    tab(.dates,"Dates")
                    tab(.locations,"Locations")
                }
                if let open {
                    Text(detail(open)).font(type(12)).foregroundStyle(muted)
                        .frame(height:32).transition(.opacity)
                }
            }.padding(4).frame(width:672).background(sand,in:RoundedRectangle(cornerRadius:8)).at(24,276,3)
            Text("\(unmatched.formatted()) unmatched metadata, \(other.formatted()) unclassified \(other == 1 ? "file":"files")")
                .font(type(12)).foregroundStyle(muted).lineLimit(1).minimumScaleFactor(0.8)
                .frame(width:430,height:34,alignment:.leading).at(24,Layout.actionY,5)
        }.frame(width:Layout.width,height:Layout.height,alignment:.topLeading).foregroundStyle(ink)
    }
}
