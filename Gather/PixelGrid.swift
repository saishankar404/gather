import SwiftUI

extension Color {
    init(_ hex:Int) { self.init(.sRGB,red:Double(hex>>16)/255,green:Double((hex>>8)&255)/255,blue:Double(hex&255)/255) }
    static let ink = Color(0x14181c), paper = Color(0xf5f1e8), hot = Color(0xff5a36)
}
enum Layout {
    static let cell = 24
    static let columns = 30, rows = 20
    static let width = CGFloat(columns * cell), height = CGFloat(rows * cell)
    static let inset:CGFloat = 24
    static let rail:CGFloat = 240
    static let actionWidth = rail-2*inset
    static let actionY = height-inset-34
}
let tones = [[0x2f7bff,0x4c8fff],[0x17a35b,0x35b871],[0xffc01e,0xffd152]]
func noise(_ a:Int,_ b:Int)->Double {
    let s = sin(Double(a)*127.1+Double(b)*311.7)*43758.5
    return s-floor(s)
}
func group(_ u:Int,_ v:Int,_ n:Int)->Int {
    if n <= 1 { return 0 }
    if n == 3 { return u<25 ? 0 : v<16 ? 1:2 }
    return min(n-1,max(0,((u-10)*20+v)*n/400))
}

struct Field: Equatable {
    var screen:Screen
    var kinds:[Int]
    var values:[Double]
    var progress:Double?
    var capacity:Double?
    var unique = 0, duplicates = 0
    var blocked:Bool { screen == .preview && capacity != nil }
    func pixel(_ u:Int,_ v:Int,_ t:Double,_ highlight:Int)->Color {
        let x = Double(u), y = Double(v)
        let h = noise(u,v)
        switch screen {
        case .launch,.scan:
            if u<10 { return .ink }
            if kinds.isEmpty { return Color(h<0.5 ? 0x262c33:0x2b323a) }
            let i = group(u,v,kinds.count)
            if screen == .scan {
                let at = kinds.count == 3 ? (x-(i==0 ? 10:25)+h)/(i==0 ? 15:5) :
                    (((x-10)*20+y+h)*Double(kinds.count)/400-Double(i))
                let done = values[i]
                if at >= done && done < 1 {
                    if progress == nil && abs(at-t.truncatingRemainder(dividingBy:2)/2)<0.07 { return .paper }
                    return at<done+0.14 && done>0 ? .paper:Color(0x262c33)
                }
            } else if highlight >= 0 && highlight != i { return Color(0xd8d3c6) }
            return Color(tones[kinds[i]][noise(u/2,v/2)<0.5 ? 1:0])
        case .preview:
            if let capacity {
                if Double(v*30+u)<capacity*600 { return Color(0x2f7bff) }
                return (Int(t*2)+u+v)%2 == 1 ? .hot:Color(0xff7a5c)
            }
            guard (7...8).contains(v), (1...28).contains(u) else { return .paper }
            let slot = (u-1)*2+v-7
            let included = Int((56*Double(unique)/Double(max(1,unique+duplicates))).rounded())
            if slot >= included { return Color(h<0.5 ? 0xb2aa9c:0xc6bfb3) }
            return Color(h<0.5 ? 0x2f7bff:0x4c8fff)
        case .done,.verified:
            if u<10 { return .ink }
            if u>=24 { return .paper }
            return Color([0x2f7bff,0x4c8fff,0x17a35b,0xffc01e][Int(noise(u/2,v/2)*4)])
        default:
            let a = (19-y)/20*0.85+h*0.14
            if screen == .error || a < (progress ?? 0) {
                if y>13+sin(x*0.4)*2 { return Color(h<0.5 ? 0x17a35b:0x46c272) }
                if y>9+sin(x*0.5+2)*2 { return Color(noise(v,u)<0.5 ? 0x5b8cff:0x7a6ae0) }
                return Color(h<0.06 ? 0xc9a0dd:v<5 ? 0x4e9bff:noise(u/2,v)<0.5 ? 0x8ec4ff:0xd9ecfa)
            }
            if screen == .merge && (progress.map{a<$0+0.05} ?? (abs(a-t.truncatingRemainder(dividingBy:2)/2)<0.05)) {
                return (u+v)%2==1 ? Color(0xffc01e):.hot
            }
            return Color((u+v)%2==1 ? 0x262c33:0x2b323a)
        }
    }
}

private struct Cell {
    let u:Int, v:Int
    let shape:Path
    let delay:Double
    static let all:[Cell] = (0..<(Layout.columns*Layout.rows)).map { index in
        let u = index % Layout.columns, v = index / Layout.columns
        let size = Layout.cell
        let shape = Path(CGRect(x:u*size,y:v*size,width:size,height:size))
        let delay = Double(u)/30*0.32 + Double(19-v)/20*0.38 + noise(u+3,v+7)*0.3
        return Cell(u:u,v:v,shape:shape,delay:delay)
    }
}

struct PixelGrid: View {
    let field:Field
    let mouse:CGPoint
    let highlight:Int
    let idle:Bool
    let origin:CGPoint
    @Environment(\.accessibilityReduceMotion) var reduced
    @Environment(\.scenePhase) var phase
    @State private var previous = [Color]()
    @State private var changed = Date()
    @State private var start = CGPoint.zero


    private func blend(_ cell:Cell,_ elapsed:Double)->Double {
        let distance = hypot(Double(cell.u)-start.x/24,Double(cell.v)-start.y/24)/36
        let delay = cell.delay*0.75 + distance*0.25
        let f = min(1,max(0,(elapsed*1.3-delay)/0.3))
        return f*f*(3-2*f)
    }
    var body: some View {
        let glow = idle && [.launch,.done,.merge].contains(field.screen)
        let sweep = field.progress == nil && [.scan,.merge].contains(field.screen)
        let active = !reduced && phase == .active && (glow || sweep || field.blocked || !previous.isEmpty)
        TimelineView(.animation(minimumInterval:field.blocked && previous.isEmpty ? 0.5:1/30,paused:!active)) { timeline in
            let t = reduced ? 0:timeline.date.timeIntervalSinceReferenceDate
            let elapsed = timeline.date.timeIntervalSince(changed)
            Canvas { ctx,_ in
                let mx = floor(mouse.x/24), my = floor(mouse.y/24)
                for (index,cell) in Cell.all.enumerated() {
                    let u = cell.u, v = cell.v
                    let c = field.pixel(u,v,t,highlight)
                    ctx.fill(cell.shape,with:.color(c))
                    if !previous.isEmpty && !reduced {
                        let f = blend(cell,elapsed)
                        if f<1 { ctx.fill(cell.shape,with:.color(previous[index].opacity(1-f))) }
                    }
                    if c != .paper && c != .ink {
                        let x = Double(u), y = Double(v)
                        let lift = max(0,1-hypot(x-mx,y-my)/3)*0.35
                        let light = glow && !reduced && (u>=10 || field.screen == .merge) ? max(0,sin(t/0.9-x*0.3-y*0.2))*0.28:0
                        if lift+light>0 { ctx.fill(cell.shape,with:.color(.white.opacity(lift+light))) }
                    }
                }
            }
        }

        .onChange(of:field) { old,new in
            guard !reduced, old.screen != new.screen || old.blocked != new.blocked else { return }
            let now = Date()
            let elapsed = now.timeIntervalSince(changed)
            previous = Cell.all.enumerated().map { i,cell in
                let color = old.pixel(cell.u,cell.v,now.timeIntervalSinceReferenceDate,-1)
                guard !previous.isEmpty else { return color }
                return previous[i].mix(with:color,by:blend(cell,elapsed))
            }
            start = origin
            changed = now
        }
        .task(id:changed) {
            guard !previous.isEmpty else { return }
            try? await Task.sleep(for:.seconds(1.05))
            if !Task.isCancelled { previous = [] }
        }
        .accessibilityHidden(true)
    }
}
