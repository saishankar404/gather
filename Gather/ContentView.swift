import SwiftUI

func type(_ size:Double = 13,_ bold:Bool = false)->Font {
    let name = bold ? "Satoshi-Bold":"Satoshi-Medium"
    if NSFont(name:name,size:size) != nil { return .custom(name,size:size) }
    return .system(size:size,weight:bold ? .bold:.medium)
}
private struct ButtonSurface: View {
    let color: Color
    var pressed = false
    private static let grain: Image = {
        let samples = (0..<4096).map { UInt8(noise($0 % 64, $0 / 64)*255) }
        let map = CGImage(width:64,height:64,bitsPerComponent:8,bitsPerPixel:8,bytesPerRow:64,
                          space:CGColorSpaceCreateDeviceGray(),bitmapInfo:[],provider:CGDataProvider(data:Data(samples) as CFData)!,
                          decode:nil,shouldInterpolate:false,intent:.defaultIntent)!
        return Image(decorative:map,scale:2)
    }()
    var body: some View {
        let shape = RoundedRectangle(cornerRadius:8,style:.continuous)
        ZStack {
            color
            Self.grain.interpolation(.none).resizable(resizingMode:.tile).opacity(color == .white ? 0.045:0.065)
            LinearGradient(colors:[.white.opacity(pressed ? 0:0.10),.black.opacity(pressed ? 0.14:0.035)],startPoint:.top,endPoint:.bottom)
            shape.strokeBorder(.black.opacity(0.09),lineWidth:0.5)
            shape.inset(by:0.5).strokeBorder(.white.opacity(pressed ? 0:0.26),lineWidth:0.5)
        }.clipShape(shape).allowsHitTesting(false)
    }
}

struct ActionStyle: ButtonStyle {
    var color:Color = .ink
    var width:CGFloat? = nil
    @Environment(\.isEnabled) var enabled
    @Environment(\.accessibilityReduceMotion) var reduced
    @State private var hover = false
    @Environment(\.isFocused) var focused
    func makeBody(configuration:Configuration)->some View {
        configuration.label.font(type(13,true)).foregroundStyle(color == .white ? Color.ink:.white)
            .padding(.horizontal,width == nil ? 16:0).frame(width:width,height:34)
            .background { ButtonSurface(color:color,pressed:configuration.isPressed) }
            .overlay { if focused { RoundedRectangle(cornerRadius:10).stroke(Color.accentColor,lineWidth:2).padding(-3) } }
            .contentShape(Rectangle()).opacity(enabled ? 1:0.48)
            .brightness(hover && enabled ? (color == .white ? -0.04:0.04):0)
            .scaleEffect(configuration.isPressed && !reduced ? 0.985:1)
            .animation(reduced ? nil:.easeOut(duration:0.13),value:hover)
            .animation(reduced ? nil:.easeOut(duration:0.12),value:configuration.isPressed)
            .onHover { hover = $0 }
    }
}
private struct Entrance:ViewModifier {
    var order:Int
    @Environment(\.accessibilityReduceMotion) var reduced
    @State private var visible = false
    func body(content:Content)->some View {
        content.opacity(visible || reduced ? 1:0)
            .allowsHitTesting(visible || reduced)
            .task {
                guard !visible && !reduced else { return }
                try? await Task.sleep(for:.milliseconds(450+order*20))
                if !Task.isCancelled { withAnimation(.timingCurve(0.25,0.1,0.25,1,duration:0.35)) { visible = true } }
            }
    }
}
extension View {
    func at(_ x:CGFloat,_ y:CGFloat,_ order:Int=0)->some View { modifier(Entrance(order:order)).offset(x:x,y:y) }
    func chip()->some View { monospacedDigit().foregroundStyle(.white).padding(.horizontal,10).frame(height:28).background(Color.ink,in:RoundedRectangle(cornerRadius:6)) }
}
struct ContentView: View {
    @ObservedObject var m:GatherModel
    @Environment(\.accessibilityReduceMotion) var reduced
    @State private var mouse = CGPoint(x:-300,y:-300)
    @State private var origin = CGPoint(x:120,y:432)
    @State private var row = -1
    @State private var idle = false
    @State private var activity = Date()
    var scan:Bool { m.screen == .scan }
    var hit:Int {
        guard m.screen == .launch && !m.sources.isEmpty else { return -1 }
        return mouse.x>=240 ? group(Int(mouse.x/24),Int(mouse.y/24),m.sources.count):row
    }
    var capacity:Double? {
        guard let free=m.stats.free, let need=m.stats.needed, free<need else { return nil }
        return Double(free)/Double(need)
    }
    var field:Field {
        Field(screen:m.screen,kinds:m.sources.map{$0.kind.rawValue},values:m.sources.map{m.fractions[$0.root] ?? 0},progress:m.meter.percent.map{Double($0)/100},capacity:capacity,unique:m.stats.unique ?? 0,duplicates:m.stats.duplicates ?? 0)
    }
    var body:some View {
        ZStack(alignment:.topLeading) {
            PixelGrid(field:field,mouse:mouse,highlight:hit,idle:idle,origin:origin)
            Group {
                switch m.screen {
                case .launch,.scan: launch
                case .preview: if capacity != nil { shortage } else { preview }
                case .merge: processing
                case .done,.verified: done
                case .checkpoint,.error: problem
                }
            }.id(m.screen)
        }
        .frame(width:Layout.width,height:Layout.height).clipped().font(type()).foregroundStyle(Color.ink)
        .background(Color.ink)
        .onContinuousHover { phase in
            if case .active(let p) = phase { let cell = CGPoint(x:floor(p.x/24)*24,y:floor(p.y/24)*24)
                if cell != mouse { mouse = cell }
                if idle { idle = false }
                if Date().timeIntervalSince(activity)>0.25 { activity = Date() } }
            else { mouse = CGPoint(x:-300,y:-300); row = -1 }
        }
        .onKeyPress(phases:.down) { _ in
            idle = false
            activity = Date()
            return .ignored
        }
        .simultaneousGesture(SpatialTapGesture().onEnded{ origin = $0.location })
        .task(id:activity) {
            try? await Task.sleep(for:.seconds(9))
            if !Task.isCancelled && !reduced { idle = true }
        }
        .onChange(of:m.screen) { idle = false; activity = Date(); row = -1 }
        .frame(maxHeight:.infinity,alignment:.top).ignoresSafeArea()
        // SwiftUI measures the fixed window below the native hidden-titlebar inset.
        .frame(width:Layout.width,height:Layout.height-32)
        .windowDismissBehavior(m.busy ? .disabled:.enabled)
        .sheet(isPresented:$m.sheet) { JobSheet(m:m) }
        .onAppear { m.run("inspect") }
    }
    func heading(_ s:String,_ size:Double=30)->some View {
        VStack(alignment:.leading,spacing:0) {
            ForEach(Array(s.components(separatedBy:"\n").enumerated()),id:\.offset) { _,line in
                Text(line).font(type(size)).tracking(size == 30 ? -0.72:-1.2).frame(height:size+4)
            }
        }.fixedSize()
    }
    private func sourceRow(_ i:Int,_ s:Source)->some View {
        let remove = "Remove \(s.name) from selection"
        return HStack(spacing:5) {
            ZStack {
                Rectangle().frame(width:5,height:5).offset(x:-2.5,y:-2.5)
                Rectangle().frame(width:5,height:5).offset(x:2.5,y:2.5)
            }.frame(width:10,height:10).foregroundStyle(Color(tones[s.kind.rawValue][0])).padding(.trailing,5)
            Text(s.name).lineLimit(1).truncationMode(.middle).frame(height:18)
            Spacer(minLength:0)
            if scan {
                Text(m.fractions[s.root].map{$0 == 1 ? "Done":"\(Int($0*100))%"} ?? "—").monospacedDigit().opacity(0.66).fixedSize()
            } else {
                if !s.label.isEmpty && s.name.caseInsensitiveCompare(s.label) != .orderedSame {
                    Text(s.label).opacity(0.66).fixedSize().font(type(12)).padding(.trailing,4)
                }
                Button { m.sources.removeAll{$0.id == s.id} } label:{ Image(systemName:"xmark").font(.system(size:10,weight:.medium)).frame(width:16,height:28).contentShape(Rectangle()).opacity(row == i ? 1:0.68) }.buttonStyle(.plain).accessibilityLabel(remove).help(remove)
            }
        }.padding(.horizontal,8).frame(width:208,height:40)
            .background(.white.opacity(row == i ? 0.08:0),in:RoundedRectangle(cornerRadius:8))
            .onHover{ row = $0 ? i:-1 }.help(s.paths.prefix(5).joined(separator:"\n"))
            .contextMenu {
                if !scan && s.paths.count > 1 {
                    ForEach(s.paths,id:\.self) { path in
                        Button("Remove " + URL(fileURLWithPath:path).lastPathComponent) {
                            guard let index = m.sources.firstIndex(where:{$0.id == s.id}) else { return }
                            m.sources[index].paths.removeAll{$0 == path}
                        }
                    }
                }
            }
    }
    private var scanningLabel:String {
        if m.stopping { return "Stopping…" }
        if m.scanned == 0 { return "Checking sources…" }
        return m.scanned == 1 ? "1 file scanned":"\(m.scanned.formatted()) files scanned"
    }
    @ViewBuilder var launch:some View {
        let n = m.sources.count
        let listTop:CGFloat = 144
        let listHeight = max(0,CGFloat(min(n,4))*44-4)
        let addTop = n == 0 ? Layout.actionY:listTop+listHeight+16
        heading(scan ? "Taking a look.":n == 0 ? "Let’s gather.":"All in\none place.")
            .foregroundStyle(.white).at(Layout.inset,56)
        if !scan && n == 0 {
            Text("Add Takeouts, folders or files.").foregroundStyle(.white.opacity(0.76)).at(24,100,1)
        }
        ScrollView {
            LazyVStack(spacing:4) {
                ForEach(Array(m.sources.enumerated()),id:\.element.id) { i,s in
                    sourceRow(i,s)
                }
            }
        }.scrollDisabled(n<=4).scrollBounceBehavior(.basedOnSize).frame(width:208,height:listHeight).foregroundStyle(.white).at(16,listTop,1)
        if scan {
            Text(scanningLabel).monospacedDigit().lineLimit(2).frame(width:118,height:36,alignment:.leading).foregroundStyle(.white).at(24,424,3)
            Button("Cancel"){m.stop()}.buttonStyle(ActionStyle(color:.white)).disabled(m.stopping).keyboardShortcut(.cancelAction).at(148,425,4)
        } else {
            Menu {
                Button("Google Takeout folder…"){m.choose(.takeout)}
                Button("Photo folder…"){m.choose(.folder)}
                Button("Individual files…"){m.choose(.files)}
            } label: {
                Label(n == 0 ? "Add sources":"Add more",systemImage:"plus").font(type(13,true)).foregroundStyle(.white)
                    .frame(height:30).padding(.horizontal,10)
            }.menuStyle(.borderlessButton).menuIndicator(.hidden)
                .frame(width:Layout.actionWidth,height:34).contentShape(Rectangle())
                .background { ButtonSurface(color:n==0 ? .hot:Color(0x292e33)) }.disabled(m.busy).at(Layout.inset,addTop,3)
            Text("Originals stay put.").foregroundStyle(.white.opacity(0.66))
                .frame(width:Layout.actionWidth,height:18)
                .at(Layout.inset,Layout.actionY-32,4)
            Button("Continue"){m.configure()}.buttonStyle(ActionStyle(color:.hot,width:Layout.actionWidth))
                .disabled(n == 0 || m.busy).opacity(n == 0 ? 0:1).allowsHitTesting(n>0)
                .accessibilityHidden(n == 0).at(Layout.inset,Layout.actionY,5)
            if mouse.x>=240 && m.sources.indices.contains(hit) {
                Text(m.sources[hit].name).lineLimit(1).truncationMode(.middle).chip()
                    .frame(width:194,alignment:.leading).offset(x:min(mouse.x+12,510),y:max(8,mouse.y-36)).allowsHitTesting(false)
            }
        }
    }
    private func metric(_ value:Int,_ label:String,_ color:Color) -> some View {
        HStack(alignment:.center,spacing:10) {
            Rectangle().fill(color).frame(width:10,height:10)
            Text(value.formatted()).font(type(28).monospacedDigit()).tracking(-0.65)
            Text(label).font(type(14)).foregroundStyle(Color.ink.opacity(0.8))
        }.frame(width:320,height:38,alignment:.leading)
    }
    private func detail(_ symbol:String,_ title:String,_ note:String) -> some View {
        HStack(alignment:.top,spacing:10) {
            Image(systemName:symbol).font(.system(size:15,weight:.medium)).frame(width:20,height:20)
            VStack(alignment:.leading,spacing:3) {
                Text(title).font(type(15,true))
                Text(note).font(type(13)).foregroundStyle(Color.ink.opacity(0.72))
            }
        }.frame(width:324,alignment:.leading)
    }
    @ViewBuilder var preview:some View {
        let s = m.stats
        let unique = s.unique ?? 0, copies = s.duplicates ?? 0
        let unmatched = s.unmatched ?? 0, other = s.other ?? 0
        let folder = URL(fileURLWithPath:m.spec.parent).lastPathComponent
        heading("Here’s the plan.",40).at(24,48)
        HStack(spacing:7) {
            Image(systemName:"folder").font(.system(size:14))
            Text(folder.isEmpty ? m.spec.parent:folder).lineLimit(1).truncationMode(.middle)
        }.frame(width:258,height:26,alignment:.trailing).help(m.spec.parent).at(438,60,1)
        metric(unique,unique == 1 ? "unique file":"unique files",Color(0x2f7bff)).at(24,112,1)
        metric(copies,copies == 1 ? "duplicate skipped":"duplicates skipped",Color(0xb2aa9c)).at(372,112,2)
        detail("internaldrive","\(gb(s.needed)) needed to build","\(gb(s.free)) available at destination").at(24,232,3)
        detail("square.on.square",copies > 0 ? "\(gb(s.skipped)) left out":"No duplicates to skip","Your originals stay put.").at(372,232,3)
        detail("calendar","Missing dates","Filled in when a reliable date is available.").at(24,294,4)
        detail("location","Locations",s.gps == true ? "Add missing locations where possible.":"Keep existing locations only.").at(372,294,4)
        Divider().frame(width:672).at(24,360,5)
        HStack(spacing:8) {
            if unmatched+other>0 {
                Image(systemName:"exclamationmark.triangle.fill").foregroundStyle(Color(0xae480f))
            }
            Text("Unmatched metadata  \(unmatched.formatted())    ·    Unclassified files  \(other.formatted())")
                .monospacedDigit()
        }.foregroundStyle(Color.ink.opacity(0.8)).at(24,374,5)
        HStack(spacing:8) {
            Button("Cancel"){m.stop()}.buttonStyle(ActionStyle(color:.white)).keyboardShortcut(.cancelAction)
            Button("Build library"){m.build()}.buttonStyle(ActionStyle(color:.hot,width:132)).help("Confirm merge and build the new library")
        }.disabled(m.stopping).frame(width:Layout.width-48,alignment:.trailing).at(24,Layout.actionY,6)
    }
    var shortage:some View {
        VStack(alignment:.leading,spacing:14) {
            heading("Short on space.")
            let shortfall = (m.stats.needed ?? 0) - (m.stats.free ?? 0)
            Text("\(gb(shortfall)) more needed. Try another folder or free up space.").fixedSize(horizontal:false,vertical:true)
            Text("\(gb(m.stats.needed)) needed · \(gb(m.stats.free)) available").monospacedDigit()
            Text(m.spec.parent).lineLimit(2).truncationMode(.middle).help(m.spec.parent).opacity(0.7)
            Button("Go back"){m.stop()}.buttonStyle(ActionStyle(color:.hot)).keyboardShortcut(.cancelAction).disabled(m.stopping)
        }.padding(20).frame(width:360,alignment:.leading).background(Color.paper,in:RoundedRectangle(cornerRadius:12)).at(24,48)
    }
    @ViewBuilder var processing:some View {
        let e = m.meter
        let labels = ["Merge":"Coming together.","Verify":"Checking your copies","Originals":"Checking originals","Recovery":"Checking saved files"]
        let phase = m.stopping ? "Stopping safely…":labels[e.phase ?? ""] ?? (m.verifying ? "Verifying library":"Getting ready")
        Group {
            Text(phase).chip().at(24,48)
            if let files = e.files, let done = e.done {
                Text("\(done.formatted()) of \(files.formatted()) \(files == 1 ? "file":"files")").chip().at(24,84,1)
            }
            if let rate = e.rate { Text((rate/1e6).formatted(.number.precision(.fractionLength(1)))+" MB/s").chip().at(24,120,2) }
            if let eta = e.eta, eta != "--", eta != "0s" { Text("\(eta) to go").chip().at(24,400,3) }
            if !m.verifying { Text("Originals stay put").chip().at(24,436,4) }

        }.opacity(idle && !m.stopping ? 0:1).animation(.easeOut(duration:reduced ? 0:0.8),value:idle)
        Button("Stop"){m.stop()}.buttonStyle(ActionStyle(color:.white,width:60)).disabled(m.stopping).at(636,310,5)
        if let pct = e.percent, !m.verifying || pct < 100 {
            Text(pct.formatted()+"%").font(type(128).monospacedDigit()).tracking(-7.68).foregroundStyle(.white).frame(width:680,height:112,alignment:.trailing).at(22,357,4)
        }
    }
    @ViewBuilder var done:some View {
        let r = m.report
        heading(m.screen == .verified ? "Library verified.":"All together.").foregroundStyle(.white).at(Layout.inset,56)
        if m.screen == .done {
            Text(gb(r.size)).font(type(40).monospacedDigit()).tracking(-1.2).lineLimit(1).minimumScaleFactor(0.84).fixedSize(horizontal:false,vertical:true).frame(width:206,height:44,alignment:.leading).foregroundStyle(.white).at(24,104,1)
            Text(r.unique == 1 ? "1 photo or video":"\((r.unique ?? 0).formatted()) photos and videos").foregroundStyle(.white).monospacedDigit().at(24,149,2)
            VStack(alignment:.leading,spacing:0) {
                Text("Copies and originals checked.").frame(height:18)
                let count = r.flagged ?? 0
                Text(count == 0 ? "No media flagged.":count == 1 ? "1 file to review.":"\(count.formatted()) files to review.").frame(height:18)
            }.monospacedDigit().foregroundStyle(.white.opacity(0.66)).at(24,188,3)
            if let skipped = m.stats.skipped, skipped > 0 {
                let a = amount(skipped)
                VStack(alignment:.leading,spacing:0) {
                    Text(a.value).font(type(30).monospacedDigit()).tracking(-0.72).frame(height:34)
                    Text(a.unit+" of copies").frame(height:18)
                    Text("skipped").frame(height:18)
                }.at(600,200,4)
            }
        }
        HStack(spacing:4) {
            Button("View report"){m.open("Summary.txt")}.help("Open the library summary")
            Button("Review"){m.open("Review.txt")}.help("See files and details to check")
        }.buttonStyle(ActionStyle()).frame(width:Layout.width-40,alignment:.trailing).at(20,14,5)
        Button("Show in Finder"){m.open()}.buttonStyle(ActionStyle(color:.hot,width:Layout.actionWidth)).at(Layout.inset,Layout.actionY,6)
    }
    @State private var messageHeight:CGFloat = 72
    var problem:some View {
        let resume = m.screen == .checkpoint
        return VStack(alignment:.leading,spacing:16) {
            heading(resume ? (m.report.spec == nil ? "Can’t read saved work":"Where were we?") :
                    m.interrupted ? "Stopped." : m.verifying ? "Couldn’t verify files":"Gather stopped.")
            let message = m.report.spec.map { s in
                let inputs = s.takeouts.count+s.selections.count
                let sources = inputs == 1 ? "1 source":"\(inputs.formatted()) sources"
                let location = s.embed_gps ? "Add missing locations":"Keep existing locations"
                let status = m.report.approved == true ? "Gather will recheck saved files.":"Review the plan before building."
                return "\(sources) · \(location)\n\(s.parent)\n\n\(status) Start over keeps unfinished files."
            } ?? m.report.message ?? "Reconnect your drives and try again."
            let details = Text(message).textSelection(.enabled).frame(maxWidth:.infinity,alignment:.leading).fixedSize(horizontal:false,vertical:true)
            ScrollView {
                details.onGeometryChange(for:CGFloat.self,of: { $0.size.height }) { messageHeight = $0 }
            }.frame(height:min(140,messageHeight)).scrollBounceBehavior(.basedOnSize)
            HStack(spacing:8) {
                if resume {
                    if m.report.spec != nil { Button("Resume"){m.run("resume")}.buttonStyle(ActionStyle(color:.hot)) }
                    Button("Start over"){m.spec = Spec(); m.sources = []; m.run("abandon")}.buttonStyle(ActionStyle())
                } else {
                    if m.verifying {
                        Button("Verify again…"){m.verify()}.buttonStyle(ActionStyle())
                        Button("Go back"){m.run("inspect")}.buttonStyle(ActionStyle(color:.white))
                    } else {
                        Button("Check saved work"){m.run("inspect")}.buttonStyle(ActionStyle())
                    }
                }
            }.disabled(m.busy)
        }.padding(resume ? 28:20).frame(width:resume ? 480:360,alignment:.leading)
            .background(Color.paper,in:RoundedRectangle(cornerRadius:12))
            .frame(width:Layout.width,height:Layout.height,alignment:resume ? .center:.topLeading)
            .at(resume ? 0:24,resume ? 0:48)
    }
}

struct JobSheet:View {
    @ObservedObject var m:GatherModel
    @State private var counts:[String]
    @State private var folder:String
    @State private var locations:Bool
    @FocusState private var editing:Int?
    init(m:GatherModel) {
        self.m = m
        _counts = State(initialValue:m.spec.counts.map{$0>0 ? String($0):""})
        _folder = State(initialValue:m.spec.parent)
        _locations = State(initialValue:m.spec.embed_gps)
    }
    private var valid:Bool { counts.allSatisfy{(Int($0) ?? 0)>0} }
    private var invalid:Bool { counts.contains{!$0.isEmpty && (Int($0) ?? 0)<1} }
    private func folderName(_ path:String) -> String {
        let url = URL(fileURLWithPath:path)
        return url.lastPathComponent.isEmpty ? path:url.lastPathComponent
    }
    private var destination:some View {
        HStack(spacing:12) {
            Image(systemName:folder.isEmpty ? "folder":"folder.fill")
                .font(.system(size:22,weight:.medium)).foregroundStyle(Color(0x2f7bff))
            VStack(alignment:.leading,spacing:2) {
                Text(folder.isEmpty ? "Save your library in…":folderName(folder)).font(type(15,true))
                Text(folder.isEmpty ? "Choose a folder outside your sources.":folder)
                    .font(type(12)).opacity(0.7)
            }.lineLimit(1).truncationMode(.middle).frame(maxWidth:.infinity,alignment:.leading)
            Button(folder.isEmpty ? "Choose…":"Change…") {
                let panel = NSOpenPanel()
                panel.canChooseFiles = false
                panel.canChooseDirectories = true
                panel.canCreateDirectories = true
                panel.message = "Choose a folder outside your sources."
                panel.prompt = "Choose"
                if panel.runModal() == .OK, let url = panel.url { folder = url.path }
            }.buttonStyle(ActionStyle(color:folder.isEmpty ? .ink:.white,width:92))
        }.padding(12).background(.white.opacity(0.65),in:RoundedRectangle(cornerRadius:12)).help(folder)
    }
    private func zipRow(_ i:Int)->some View {
        let path = m.spec.takeouts[i]
        let bad = !counts[i].isEmpty && (Int(counts[i]) ?? 0)<1
        return HStack(spacing:10) {
            Image(systemName:"doc.zipper").foregroundStyle(Color(0x2f7bff)).font(.system(size:16))
            Text(folderName(path)).lineLimit(1).truncationMode(.middle).help(path)
                .frame(maxWidth:.infinity,alignment:.leading)
            TextField("Count",text:$counts[i]).focused($editing,equals:i)
                .textFieldStyle(.plain).monospacedDigit().multilineTextAlignment(.center)
                .frame(width:78,height:32).background(.white,in:RoundedRectangle(cornerRadius:7))
                .overlay { RoundedRectangle(cornerRadius:7).strokeBorder(bad ? Color.hot:editing == i ? Color(0x2f7bff):Color.ink.opacity(0.14),lineWidth:editing == i || bad ? 1.5:0.5) }
                .accessibilityLabel("Expected ZIP count for "+path)
        }.padding(.horizontal,2)
    }
    var body:some View {
        VStack(alignment:.leading,spacing:18) {
            Text("Set up your library").font(type(28)).tracking(-0.7).frame(height:34)
            destination
            if !counts.isEmpty {
                VStack(alignment:.leading,spacing:5) {
                    Text("How many ZIPs?").font(type(15,true))
                    Text(invalid ? "Enter a whole number greater than zero.":"Use the total on each Takeout download list.")
                        .foregroundStyle(invalid ? Color(0xa63117):Color.ink.opacity(0.72))
                    ScrollView {
                        VStack(spacing:8) {
                            ForEach(counts.indices,id:\.self) { i in zipRow(i) }
                        }
                    }.frame(height:min(112,CGFloat(counts.count)*40-8)).scrollBounceBehavior(.basedOnSize).padding(.top,4)
                }
            }
            Divider()
            HStack(spacing:14) {
                VStack(alignment:.leading,spacing:3) {
                    Text("Fill in missing locations").font(type(14,true))
                    Text("Use Google Photos locations on copies.\nExisting locations stay either way.").opacity(0.72).fixedSize(horizontal:false,vertical:true)
                }.frame(maxWidth:.infinity,alignment:.leading)
                Toggle("Fill in missing locations",isOn:$locations).labelsHidden().toggleStyle(.switch).tint(Color(0x17a35b))
            }
            HStack(spacing:8) {
                Button("Cancel"){m.sheet=false}.buttonStyle(ActionStyle(color:.white)).keyboardShortcut(.cancelAction)
                Button("Scan files"){
                    guard valid && !folder.isEmpty else { return }
                    m.spec.parent = folder
                    m.spec.embed_gps = locations
                    m.spec.counts = counts.compactMap{Int($0)}
                    m.run("start")
                }.buttonStyle(ActionStyle(color:.hot,width:108)).keyboardShortcut(.defaultAction).disabled(folder.isEmpty || !valid)
            }.frame(maxWidth:.infinity,alignment:.trailing)
        }.padding(24).frame(width:480).font(type()).foregroundStyle(Color.ink)
            .background(Color.paper).presentationBackground(Color.paper).preferredColorScheme(.light)
    }
}
