import Foundation
#if canImport(CoreGraphics)
import CoreGraphics
#endif

// UIKit view ownership is a controlled boundary; geometry/choreography and both
// renderer loops below are extracted from the pinned production sources.
// PRODUCTION_CORNER_RADII
final class UIColor {
    static let white=UIColor()
}
final class CALayer {}
final class UIView {
    let layer=CALayer()
    weak var superview:UIView?
    var subviews:[UIView]=[]
    func addSubview(_ view:UIView){view.removeFromSuperview();subviews.append(view);view.superview=self}
    func removeFromSuperview(){superview?.subviews.removeAll{$0 === self};superview=nil}
}
struct NavigationExpansionLabel {
    enum Coloring {case recolor(UIColor),multiply([CALayer],UIColor),none}
    let view=UIView()
    let textSize:CGSize,screenCenter:CGPoint
    var coloring=Coloring.none
}
struct SourceLoan {var labels:[NavigationExpansionLabel]}
struct DestinationLoan {
    var labels: [NavigationExpansionLabel]
    var labelColors: [UIColor]
    var holdsHeader = false
}
// PRODUCTION_GEOMETRY
// PRODUCTION_CURVE
// PRODUCTION_CHOREOGRAPHY
final class LabelBoundary {
    // PRODUCTION_LABEL_HOST
    let view=UIView(),cardContentView=UIView()
    var labelHosts:[LabelHost]=[]
    func mount(_ label:NavigationExpansionLabel,in host:UIView,group:UIView?,colorLayer:CALayer?){host.addSubview(label.view)}
    func begin(_ sourceLoan:SourceLoan,_ destinationLoan:DestinationLoan)->[ExpansionLabelGeometry] {
        // PRODUCTION_GEOMETRY_LOOPS
        // PRODUCTION_HOST_LOOPS
        return labels
    }
}
func check(_ value:@autoclosure()->Bool,_ message:String){
    if !value(){FileHandle.standardError.write(Data((message+"\n").utf8));exit(91)}
}
@main struct ProfileExpansionTests {
    static func main(){
        var framesChecked=0
        // First case independently reproduces all three matching-dSYM crashes.
        let counts=[(2,1),(0,1)]+(0...4).flatMap{s in (0...4).map{(s,$0)}}
        for (s,d) in counts {
            for scale in [CGFloat(0.8),1.0,1.8] {
                let source=SourceLoan(labels:(0..<s).map{NavigationExpansionLabel(textSize:CGSize(width:CGFloat(120-10*$0),height:18*scale),screenCenter:CGPoint(x:195,y:60+CGFloat($0)*22))})
                let destination=DestinationLoan(labels:(0..<d).map{NavigationExpansionLabel(textSize:CGSize(width:CGFloat(170-10*$0),height:24*scale),screenCenter:CGPoint(x:195,y:340+CGFloat($0)*28))},labelColors:d>0 ? [UIColor()]:[])
                let host=LabelBoundary(),geometry=host.begin(source,destination)
                check(geometry.count==max(s,d) && host.labelHosts.count==geometry.count,"label host and frame counts must agree")
                for i in 0..<s {check(host.labelHosts[i].source?.view === source.labels[i].view,"source label identity retained")}
                for i in 0..<d {check(host.labelHosts[i].destination?.view === destination.labels[i].view,"destination label identity retained")}
                for i in 0..<min(s,d) {
                    check(geometry[i].sourceCenter==source.labels[i].screenCenter && geometry[i].destinationCenter==destination.labels[i].screenCenter,"paired title/status geometry retained")
                }
                for path in [ExpansionPath.origin,.photo] {
                    for opening in [false,true] {
                        let g=ExpansionGeometry(screenSize:CGSize(width:390,height:844),screenCornerRadii:CornerRadii(uniform:48),origin:CGRect(x:100,y:40,width:190,height:52),companion:nil,companionPhotoDiameter:38,avatar:CGRect(x:150,y:180,width:90,height:90),photo:path == .photo ? CGRect(x:0,y:0,width:390,height:320):nil,labels:geometry,carriedEdge:420,appearing:[])
                        let choreography=ExpansionChoreography(geometry:g,path:path,duration:0.48)
                        let start=choreography.frame(ExpansionClock(time:0,isOpening:opening),press:.none)
                        let end=choreography.frame(ExpansionClock(time:1,isOpening:opening),press:.none)
                        for i in 0..<s {
                            check(abs(start.labels[i].center.y-source.labels[i].screenCenter.y)<0.001 && start.labels[i].sourceAlpha>0.999,"source text starts visible at its original position")
                            check(end.labels[i].sourceAlpha<0.001,"source-only text fades out at the destination")
                        }
                        for i in 0..<d {
                            check(abs(end.labels[i].center.y-destination.labels[i].screenCenter.y)<0.001 && end.labels[i].destinationAlpha>0.999,"profile text lands visible at its original position")
                        }
                        let frames:[ExpansionFrame]=[-0.08,0,0.2,0.5,0.75,1,1.1].map{choreography.frame(ExpansionClock(time:$0,isOpening:opening),press:.none)}
                        for (index,_) in host.labelHosts.enumerated() {
                            // PRODUCTION_FRAME_LOOKUP
                            check(labels.count==frames.count,"every animation sample has a label")
                            for label in labels {
                                check(label.center.x.isFinite && label.center.y.isFinite && label.sourceScale.isFinite && label.destinationScale.isFinite,"label geometry stays finite")
                                framesChecked+=1
                            }
                        }
                    }
                }
            }
        }
        print("Profile expansion: 25 header combinations plus two focused cases, three text sizes, both paths/directions; \(framesChecked) label samples passed")
    }
}
