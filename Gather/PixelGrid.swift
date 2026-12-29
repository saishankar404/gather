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
    var showSavings = false
    static let planPaper = Color(0xf7f5f0)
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
            return Self.planPaper
        case .done,.verified:
            if u<10 { return .ink }
            if screen == .verified && u >= 24 { return .paper }
            if showSavings && u >= 24 && v >= 16 { return .paper }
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
    @State private var breaths:[PixelBreath] = []

    @State private var fills:[WelcomeFill] = []
    private var welcome:Bool { field.screen == .launch && field.kinds.isEmpty }

    private func ripple(at point:CGPoint) {
        fills = Array(fills.suffix(2)) + [WelcomeFill(point:point)]
    }

    private var artwork:Path {
        var area = Path(CGRect(x:240,y:0,width:480,height:480))
        if field.showSavings { area.addRect(CGRect(x:576,y:384,width:144,height:96)) }
        return area
    }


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
        let reacting = !breaths.isEmpty || !fills.isEmpty
        TimelineView(.animation(minimumInterval:field.blocked && previous.isEmpty ? 0.5:(reacting ? 1/60:1/30),paused:!active && !reacting)) { timeline in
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
                    if welcome && u>=10 {
                        for fill in fills {
                            fill.paint(cell,in:&ctx,at:timeline.date,reduced:reduced)
                        }
                    }
                    if c != .paper && c != .ink && c != Field.planPaper {
                        let x = Double(u), y = Double(v)
                        let lift = max(0,1-hypot(x-mx,y-my)/3)*0.35
                        let light = glow && !reduced && (u>=10 || field.screen == .merge) ? max(0,sin(t/0.9-x*0.3-y*0.2))*0.28:0
                        if lift+light>0 { ctx.fill(cell.shape,with:.color(.white.opacity(lift+light))) }
                    }
                }
                if field.screen == .done && !breaths.isEmpty {
                    ctx.clip(to:artwork,style:FillStyle(eoFill:true))
                    for breath in breaths { breath.draw(&ctx,at:timeline.date,reduced:reduced) }
                }
            }
        }
        .onTapGesture { point in
            guard artwork.contains(point,eoFill:true) else { return }
            if welcome { ripple(at:point); return }
            guard field.screen == .done else { return }
            breaths = Array(breaths.suffix(1)) + [PixelBreath(point:point)]
        }
        .onValueChange(of:welcome) { _, _ in fills.removeAll() }
        .task(id:fills.last?.born) {
            guard !fills.isEmpty else { return }
            try? await Task.sleep(for:.milliseconds(reduced ? 220:4050))
            if !Task.isCancelled { fills.removeAll() }
        }
        .task(id:breaths.last?.born) {
            guard !breaths.isEmpty else { return }
            try? await Task.sleep(for:.milliseconds(reduced ? 200:2200))
            if !Task.isCancelled { breaths.removeAll() }
        }
        .onValueChange(of:field) { old,new in
            guard !reduced, old.screen != new.screen || old.blocked != new.blocked else { return }
            let now = Date()
            let elapsed = now.timeIntervalSince(changed)
            previous = Cell.all.enumerated().map { i,cell in
                let color = old.pixel(cell.u,cell.v,now.timeIntervalSinceReferenceDate,-1)
                guard !previous.isEmpty else { return color }
                let fraction = blend(cell,elapsed)
                if #available(macOS 15.0, *) {
                    return previous[i].mix(with:color,by:fraction)
                } else {
                    let from = NSColor(previous[i]).usingColorSpace(.sRGB)
                    let to = NSColor(color).usingColorSpace(.sRGB)
                    guard let from, let to, let mixed = from.blended(withFraction:fraction, of:to) else { return color }
                    return Color(nsColor:mixed)
                }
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

// A short intake followed by a broad, irregular wave through the same tiles.
private struct PixelBreath {
    let point:CGPoint
    let born = Date()

    func draw(_ ctx:inout GraphicsContext, at now:Date, reduced:Bool) {
        let age = max(0,now.timeIntervalSince(born))
        guard age < 2.2 else { return }
        if reduced {
            if age < 0.18 {
                let square = CGRect(x:Int(point.x/48)*48,y:Int(point.y/48)*48,width:48,height:48)
                ctx.fill(Path(square),with:.color(.white.opacity(0.25)))
            }
            return
        }
        let intake = max(0,1-age/0.38)
        let front = (age-0.24)*515
        for row in 0..<10 {
            for col in 5..<15 {
                let dx = Double(col*48+24)-point.x
                let dy = Double(row*48+24)-point.y
                let radius = hypot(dx,dy)
                let angle = atan2(dy,dx)
                let bend = 0.055*sin(3*angle+age*2)+0.035*cos(5*angle-age*3)
                let distance = radius*(1+bend)+12*(noise(col,row)-0.5)
                let offset = front-distance
                let falloff = max(0,1-radius/960)
                let pull = intake*sin(.pi*intake)*exp(-radius/140)
                let crest = exp(-pow(offset/68,2))*falloff
                let wake = exp(-pow((offset-112)/125,2))*falloff
                let tile = Path(CGRect(x:col*48,y:row*48,width:48,height:48))
                let shade = 0.44*pull+0.32*wake
                if shade > 0.005 { ctx.fill(tile,with:.color(Color(0x0d1834).opacity(shade))) }
                if crest > 0.005 {
                    ctx.fill(tile,with:.color(Color(0xffefb4).opacity(0.64*crest)))
                }
            }
        }
    }
}

private struct WelcomeFill {
    let point:CGPoint
    let born = Date()

    func paint(_ cell:Cell, in context:inout GraphicsContext, at now:Date, reduced:Bool) {
        let dx = Double(cell.u)*24+12-point.x
        let dy = Double(cell.v)*24+12-point.y
        let age = now.timeIntervalSince(born)
        if reduced {
            if abs(dx)<=12 && abs(dy)<=12 && age<0.2 {
                context.fill(cell.shape,with:.color(Color(0x55b1fb).opacity(0.6)))
            }
            return
        }
        let distance = hypot(dx,dy)
        let arrival = distance/475 + noise(cell.u,cell.v)*0.055
        let local = age-arrival
        guard local > 0 && local < 2.45 else { return }
        func smooth(_ x:Double) -> Double {
            let v = min(1,max(0,x))
            return v*v*(3-2*v)
        }
        let opacity = smooth(local/0.32)*(1-smooth((local-1.35)/1.1))
        let kind = group(cell.u,cell.v,3)
        let shade = noise(cell.u/2,cell.v/2)<0.5 ? 1:0
        let color = Color(tones[kind][shade])
        context.fill(cell.shape,with:.color(color.opacity(opacity*0.94)))
        let crest = smooth(local/0.23)*(1-smooth((local-0.23)/0.44))
        context.fill(cell.shape,with:.color(.white.opacity(crest*0.23)))
    }
}
