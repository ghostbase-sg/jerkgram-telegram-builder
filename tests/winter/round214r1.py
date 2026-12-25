from pathlib import Path
import subprocess as sp,sys,tempfile,shutil
base=Path(sys.argv[1])/'submodules/LegacyComponents'
def body(text,name):
 a=text.index(name)
 return text[a:text.index('\n}',a)+2]
v=(base/'Sources/TGMediaPickerGalleryVideoItemView.m').read_text()
ctx=(base/'Sources/TGMediaEditingContext.m').read_text()
h=(base/'PublicHeaders/LegacyComponents/TGVideoEditAdjustments.h').read_text()
enum=h[h.index('typedef enum'):h.index('@interface')]
view='\n'.join(body(v,k) for k in ['- (void)_layoutPlayerView\n','- (void)_layoutPlayerViewWithCropRect:', '- (void)jgToggleRound\n'])
view=view[:view.index('- (void)jgToggleRound')]+v[v.index('- (void)jgStopRoundAnimations'):v.index('- (void)toggleSendAsGif:')]
helpers=v[v.index('// JG round geometry.'):v.index('@interface TGMediaPickerGalleryVideoItemView')]
fields=v[v.index('    UIPanGestureRecognizer *_jgPan;'):v.index('    TGMediaPickerGalleryFetchResultItem *_fetchItem;')]
toggle=body(ctx,'- (void)jgKeepRoundTrimForItem:')+'\n'+body(ctx,'- (CGRect)jgOriginalCropForItem:')+'\n'+body(ctx,'- (CGRect)jgSavedRoundCropForItem:')+'\n'+body(ctx,'- (void)jgSetRoundAdjustments:')
write=body(ctx,'- (void)setAdjustments:')
assert '_playerWrapperView.layer.mask = nil;' in body(v,'- (void)prepareForRecycle')
assert '_playerWrapperView.layer.mask = nil;' in body(v,'- (void)setItem:(TGMediaPickerGalleryVideoItem *)item')
src=r'''
#include <stdbool.h>
#include <stdio.h>
#include <math.h>
#include <float.h>
#include <string.h>
#define MAX(a,b) ((a)>(b)?(a):(b))
#define CGRectZero ((CGRect){{0,0},{0,0}})
#define CGRectEqualToRect(a,b) (memcmp(&(a),&((CGRect[]){b})[0],sizeof(CGRect))==0)
#define CGRectGetMidX(r) ((r).origin.x+(r).size.width*0.5)
#define CGRectGetMidY(r) ((r).origin.y+(r).size.height*0.5)
#define CGAffineTransformIdentity 1.0
#define UIAccessibilityIsReduceMotionEnabled() false
#define CMTimeGetSeconds(x) (x)
typedef bool BOOL;
typedef double CATransform3D;
#include <assert.h>
#define nil ((id)0)
#define MIN(a,b) ((a)<(b)?(a):(b))
#define __unused __attribute__((unused))
typedef double CGFloat,NSTimeInterval,CGAffineTransform;
typedef int UIImageOrientation;
enum {UIImageOrientationUp, UIImageOrientationLeft,UIImageOrientationRight};
typedef struct {double width,height;} CGSize;
typedef struct {double x,y;} CGPoint;
typedef struct {CGPoint origin;CGSize size;} CGRect;
#define CGPointZero ((CGPoint){0,0})
#define CGSizeZero ((CGSize){0,0})
#define CGRectMake(a,b,c,d) ((CGRect){{a,b},{c,d}})
#define CGRectIsEmpty(r) ((r).size.width<=0 || (r).size.height<=0)
#define CGSizeEqualToSize(s,t) ((s).width==(t).width && (s).height==(t).height)
#define CGPointMake(a,b) ((CGPoint){a,b})
#define CGSizeMake(a,b) ((CGSize){a,b})
#define CGAffineTransformMakeScale(a,b) (a)
#define CGAffineTransformScale(a,b,c) (a)
#define TGRotationForOrientation(o) (o)
#define CGAffineTransformMakeRotation(a) (a)
#define TGScaleToSize(a,b) (a)
#define TGRotatedContentSize(a,b) (a)
''' + enum + r'''
@protocol NSObject
-(bool)isKindOfClass:(Class)c;
@end
__attribute__((objc_root_class))
@interface NSObject <NSObject> { Class isa; }
+(id)alloc; -(id)init; +(Class)class;
@end
@interface NSString:NSObject
-(NSString*)stringByAppendingString:(NSString*)s;
@end
@interface NSValue:NSObject { @public CGRect raw; }
@property(readonly) CGRect CGRectValue;
+(id)valueWithCGRect:(CGRect)r;
+(id)valueWithCGPoint:(CGPoint)p;
+(id)valueWithCATransform3D:(CATransform3D)t;
@end
@protocol TGMediaEditableItem <NSObject>
@property(readonly) NSString *uniqueIdentifier;
@end
@protocol TGMediaEditAdjustments <NSObject>
@property(readonly) CGRect cropRect;
@property(readonly) CGSize originalSize;
@property(readonly) int cropOrientation;
@property(readonly) bool cropMirrored;
-(bool)cropAppliedForAvatar:(bool)b;
-(bool)isCropEqualWith:(id)o;
@end
@interface NSNull:NSObject
+(id)null;
@end
@interface NSNumber:NSObject
+(id)numberWithDouble:(double)v;
+(id)numberWithBool:(bool)b;
+(id)numberWithInt:(int)b;
@end
@interface NSMutableDictionary:NSObject {id keys[8],vals[8];}
-(id)objectForKey:(id)key;
-(void)setObject:(id)o forKey:(id)key;
-(void)removeObjectForKey:(id)key;
-(id)objectForKeyedSubscript:(id)key;
-(void)setObject:(id)o forKeyedSubscript:(id)key;
@end
@interface TGVideoEditAdjustments:NSObject <TGMediaEditAdjustments> {
@public double a,b;int q;CGRect rect;
}
@property(readonly) CGSize originalSize;
@property(readonly) double videoStartValue;
-(id)editAdjustmentsWithPreset:(int)p videoStartValue:(double)f trimStartValue:(double)a trimEndValue:(double)b;
@property(readonly) double trimStartValue,trimEndValue,cropLockedAspectRatio,cropRotation;
@property(readonly) TGMediaVideoConversionPreset preset;
@property(readonly) CGRect cropRect;
@property(readonly) int cropOrientation;
@property(readonly) bool sendAsGif,cropMirrored;
@property(readonly) id toolValues,paintingData;
-(id)editAdjustmentsWithPreset:(int)p maxDuration:(double)d;
+(id)editAdjustmentsWithOriginalSize:(CGSize)s cropRect:(CGRect)r cropOrientation:(int)o cropRotation:(double)t cropLockedAspectRatio:(double)l cropMirrored:(bool)m trimStartValue:(double)start trimEndValue:(double)end toolValues:(id)tools paintingData:(id)pd sendAsGif:(bool)gif preset:(int)p;
@end
@interface Pipe:NSObject
@property(readonly) void (^sink)(id);
@end
@interface TGMediaAdjustmentsUpdate:NSObject
+(id)adjustmentsUpdateWithItem:(id)item adjustments:(id)a;
@end
@interface Context:NSObject {
 NSMutableDictionary *_jgRoundOriginals,*_adjustments,*_jgRoundCrops;
 Pipe *_cropPipe,*_adjustmentsPipe;
}
@property(readonly) bool jgRoundVideoAllowed;
-(void)jgKeepRoundTrimForItem:(id)item;
-(CGRect)jgOriginalCropForItem:(id)item;
-(CGRect)jgSavedRoundCropForItem:(id)item;
-(NSString*)_contextualIdForItemId:(NSString*)key;
-(NSObject<TGMediaEditAdjustments> *)adjustmentsForItem:(NSObject<TGMediaEditableItem> *)item;
-(void)setAdjustments:(NSObject<TGMediaEditAdjustments> *)a forItem:(NSObject<TGMediaEditableItem> *)item;
''' + next(x for x in (base/'PublicHeaders/LegacyComponents/TGMediaEditingContext.h').read_text().splitlines() if 'jgSetRoundAdjustments:' in x) + r'''
@end
enum {UIGestureRecognizerStateBegan=1,UIGestureRecognizerStateChanged,UIGestureRecognizerStateEnded,UIGestureRecognizerStateCancelled,UIGestureRecognizerStateFailed};
@interface View:NSObject <TGMediaEditableItem> {
@public Context *ctx; NSString *key; double startVal,endVal,cap,now,rad;CGPoint center_,movement;CGRect bounds_;int state_;
}
@property(readonly) Context *editingContext;
@property(readonly) View *view,*presentationLayer,*currentItem;
@property(assign) id delegate,fromValue,toValue,timingFunction;
@property int numberOfTapsRequired,state,numberOfTouches;
@property bool clipsToBounds,enabled;
@property double cornerRadius,scale,duration,currentTime;
-(void)removeAnimationForKey:(id)key;
-(id)animationForKey:(id)key;
-(id)valueForKeyPath:(id)key;
-(void)addAnimation:(id)animation forKey:(id)key;
+(View*)animationWithKeyPath:(NSString*)p;
+(View*)functionWithName:(NSString*)name;
-(id)initWithTarget:(id)t action:(SEL)a;
-(void)addGestureRecognizer:(View*)g;
-(void)requireGestureRecognizerToFail:(View*)g;
-(CGPoint)convertPoint:(CGPoint)p fromView:(id)v;
-(CGPoint)locationInView:(View*)v;
-(CGPoint)translationInView:(View*)v;
-(void)setTranslation:(CGPoint)p inView:(View*)v;
-(BOOL)isDescendantOfView:(View*)v;
+(void)performWithoutAnimation:(void(^)(void))block;
@property(readonly) id<TGMediaEditableItem> editableMediaItem;
@property(readonly) View *asset,*layer;
@property(readonly) CGSize originalSize;
@property CGRect frame,bounds;
@property CGPoint center,position;
@property CGAffineTransform transform;
@property(assign) id mask,path;
@property(readonly) id CGPath;
@property double trimStartValue,trimEndValue,value,maximumLength;
-(void)setTrimApplied:(bool)b;
-(void)_layoutTrimCurtainViews;
-(void)pop_removeAllAnimations;
-(void)set:(id)v;
+(id)layer;
+(View*)bezierPathWithOvalInRect:(CGRect)rect;
+(CGSize)fittedContentSize:(CGRect)r orientation:(int)o originalSize:(CGSize)s;
+(CGRect)fittedCropRect:(CGRect)r originalSize:(CGSize)s keepOriginalSize:(bool)b;
+(id)single:(id)v;
@end
#define TGPhotoDrawingController View
#define CAShapeLayer View
#define UIBezierPath View
#define SSignal View
#define TGMediaEditingContext Context
#define CALayer View
#define CAMediaTimingFunction View
#define CABasicAnimation View
#define kCAMediaTimingFunctionEaseInEaseOut nil
#define UIPinchGestureRecognizer View
#define UIPanGestureRecognizer View
#define UITapGestureRecognizer View
#define UIGestureRecognizer View
#define UITouch View
#define UIView View
static int seeks;
static double lastSeek;
''' + helpers + r'''
@interface ScrollItem:NSObject
-(bool)allowsScrollingAtPoint:(CGPoint)p;
@end
@interface Gallery:ScrollItem {
@public View *it,*_playerView,*_playerWrapperView,*_imageView,*_videoView,*_paintingImageView,*_containerView,*_playerContainerView,*_contentWrapperView,*_contentView,*_entitiesView,*_scrubberView,*_coverScrubberView,*_editableItemVariable;
 CGSize _videoDimensions;
 double _videoDuration,_chaseTime;
 bool _chasingTime,_isCoverEditing;
 View *_videoContentView,*_actionButton,*_tapGestureRecognizer,*_player;
''' + fields + r'''
}
@property(readonly) View *item,*window;
-(void)jgCommitRoundCrop;
@property(readonly) CGRect frame;
-(id)editableMediaItem;
-(void)updatePlayerRange:(double)e;
-(void)_seekToPosition:(double)p manual:(bool)b;
-(bool)itemIsLivePhoto;
@end
@implementation Context
''' + toggle + '\n' + write + r'''
@end
@implementation Gallery
''' + view + '\n@end\n'
with tempfile.TemporaryDirectory() as tmp:
 p=Path(tmp)/'video.m'
 p.write_text(src)
 sp.run(['clang','-fobjc-runtime=ios-15.0','-fobjc-arc','-fblocks','-fsyntax-only','-Werror','-Wno-incomplete-implementation',str(p)],check=True)
 print('PASS Clang ARC syntax: both layout methods, toggle, snapshot and setter. UIKit declarations substituted.',flush=True)
 # GNU runtime lacks ARC/subscripting and Apple pipes. Keep the actual setter
 # guard, replace final dictionary and notification delivery with a test sink.
 sink=write[:write.index('    id<TGMediaEditAdjustments> previousAdjustments')] + '''
 if (!_adjustments) _adjustments=[[NSMutableDictionary alloc] init];
 [_adjustments setObject:adjustments forKey:itemId];
}
-(bool)jgRoundVideoAllowed{return true;}
-(NSString*)_contextualIdForItemId:(NSString*)key{return key;}
-(id)adjustmentsForItem:(id<TGMediaEditableItem>)item{return [_adjustments objectForKey:item.uniqueIdentifier];}
'''
 test=src.replace(write,sink).replace('@implementation Gallery','''@implementation ScrollItem
-(bool)allowsScrollingAtPoint:(CGPoint)p{return true;}
@end
@implementation Gallery
-(View*)window{return nil;}
-(View*)item{return it;}
-(bool)itemIsLivePhoto{return false;}
-(void)updatePlayerRange:(double)e{}
-(void)_seekToPosition:(double)p manual:(bool)b{seeks++;lastSeek=p;}
-(id)editableMediaItem{return it;}
-(CGRect)frame{return CGRectMake(0,0,320,480);}
''') + r'''
extern id class_createInstance(Class c,unsigned long extra);
@implementation NSObject
+(id)alloc{return class_createInstance(self,0);}
-(id)init{return self;}
+(Class)class{return self;}

-(bool)isKindOfClass:(Class)c{return isa==c;}
@end
@implementation NSString @end
@implementation NSNumber
+(id)numberWithDouble:(double)v{return nil;}
@end
@implementation NSValue
+(id)valueWithCGRect:(CGRect)r{NSValue *v=[NSValue alloc];v->raw=r;return v;}
-(CGRect)CGRectValue{return raw;}
@end
@implementation NSNull
+(id)null{static id n;if (!n) n=[NSNull alloc];return n;}
@end
@implementation NSMutableDictionary
-(id)objectForKey:(id)key{for(int i=0;i<8;i++)if(keys[i]==key)return vals[i];return nil;}
-(void)setObject:(id)o forKey:(id)key{for(int i=0;i<8;i++)if(keys[i]==key||!keys[i]){keys[i]=key;vals[i]=o;return;}assert(0);}
-(void)removeObjectForKey:(id)key{[self setObject:nil forKey:key];}
@end
static TGVideoEditAdjustments *make(double a,double b,int q,CGRect r){
 TGVideoEditAdjustments *x=[TGVideoEditAdjustments alloc];x->a=a;x->b=b;x->q=q;x->rect=r;return x;
}
@implementation TGVideoEditAdjustments
-(CGSize)originalSize{return CGSizeMake(640,480);}
-(double)videoStartValue{return 0;}
-(id)editAdjustmentsWithPreset:(int)p videoStartValue:(double)f trimStartValue:(double)x trimEndValue:(double)y{return make(x,y,p,rect);}
-(double)trimStartValue{return a;}
-(double)trimEndValue{return b;}
-(TGMediaVideoConversionPreset)preset{return q;}
-(CGRect)cropRect{return rect;}
-(double)cropRotation{return 0;}
-(double)cropLockedAspectRatio{return 0;}
-(int)cropOrientation{return 0;}
-(bool)cropMirrored{return false;}
-(bool)sendAsGif{return false;}
-(id)paintingData{return nil;}
-(id)toolValues{return nil;}
-(id)editAdjustmentsWithPreset:(int)p maxDuration:(double)d{return make(a,b,p,rect);}
+(id)editAdjustmentsWithOriginalSize:(CGSize)s cropRect:(CGRect)r cropOrientation:(int)o cropRotation:(double)t cropLockedAspectRatio:(double)l cropMirrored:(bool)m trimStartValue:(double)start trimEndValue:(double)end toolValues:(id)tools paintingData:(id)pd sendAsGif:(bool)gif preset:(int)p{return make(start,end,p,r);}
@end
static bool maskState;
@implementation View
-(double)trimStartValue{return startVal;}
-(double)trimEndValue{return endVal;}
-(double)maximumLength{return cap;}
-(void)setTrimStartValue:(double)x{startVal=x;}
-(void)setTrimEndValue:(double)x{endVal=x;}
-(void)setMaximumLength:(double)x{cap=x;}
-(void)setValue:(double)x{now=x;}
-(double)value{return now;}
-(void)setCornerRadius:(double)r{rad=r;maskState=r>0;}
-(double)cornerRadius{return rad;}
-(void)setTransform:(double)t{}
-(double)transform{return 1;}
-(View*)presentationLayer{return nil;}
-(void)setBounds:(CGRect)b{bounds_=b;}
-(void)setCenter:(CGPoint)p{center_=p;}
-(CGPoint)center{return center_;}
-(CGPoint)position{return center_;}
-(void)setEnabled:(bool)e{}
-(void)setClipsToBounds:(bool)b{}
-(void)setDelegate:(id)d{}
-(id)initWithTarget:(id)t action:(SEL)a{return self;}
-(void)setNumberOfTapsRequired:(int)n{}
-(void)removeAnimationForKey:(id)key{}
-(id)animationForKey:(id)key{return nil;}
-(void)pop_removeAllAnimations{}
-(int)state{return state_;}
-(void)setState:(int)s{state_=s;}
-(CGPoint)translationInView:(View*)v{return movement;}
-(void)setTranslation:(CGPoint)p inView:(View*)v{movement=p;}
+(void)performWithoutAnimation:(void(^)(void))block{block();}
-(CGRect)frame{return self.bounds;}
-(void)setTrimApplied:(bool)b{}
-(void)_layoutTrimCurtainViews{}
-(Context*)editingContext{return ctx;}
-(NSString*)uniqueIdentifier{return key;}
-(id<TGMediaEditableItem>)editableMediaItem{return self;}
-(View*)asset{return self;}
-(CGSize)originalSize{return CGSizeMake(640,480);}
-(View*)layer{return self;}
-(void)setFrame:(CGRect)r{bounds_=CGRectMake(0,0,r.size.width,r.size.height);}
-(CGRect)bounds{return bounds_;}
-(void)setMask:(id)m{}
+(id)layer{return [View alloc];}
-(void)setPath:(id)p{}
+(View*)bezierPathWithOvalInRect:(CGRect)r{return nil;}
+(CGSize)fittedContentSize:(CGRect)r orientation:(int)o originalSize:(CGSize)s{return s;}
+(CGRect)fittedCropRect:(CGRect)r originalSize:(CGSize)s keepOriginalSize:(bool)b{return r;}
+(id)single:(id)v{return v;}
@end
static Gallery* gallery(View*it,double duration){
 Gallery*g=[Gallery alloc];g->it=it;g->_scrubberView=[View alloc];g->_coverScrubberView=[View alloc];g->_videoDuration=duration;g->_videoDimensions=CGSizeMake(640,480);g->_playerWrapperView=[View alloc];g->_playerView=[View alloc];g->_playerContainerView=[View alloc];g->_containerView=[View alloc];g->_containerView.frame=CGRectMake(0,0,320,480);g->_scrubberView.value=17;[g _layoutPlayerView];return g;
}
int main(){
 Context *ctx=[Context alloc];
 View *item=[View alloc],*other=[View alloc];
 item->ctx=other->ctx=ctx;item->key=[NSString alloc];other->key=[NSString alloc];
 CGRect original=CGRectMake(13,16,360,240);
 for(int n=0;n<5;n++){
   double duration=n==2?23:120,start=n==1?15:0,end=n==1?105:duration;
   TGVideoEditAdjustments *saved=n==3?nil:make(start,n==4?0:end,TGMediaVideoConversionPresetCompressedHigh,original);
   [ctx setAdjustments:saved forItem:item];
   for(int i=0;i<12;i++){
     Gallery *active=gallery(item,duration);[active jgToggleRound];
     assert(active->_scrubberView.value==17 && active->_coverScrubberView.value==17);
     TGVideoEditAdjustments *round=(TGVideoEditAdjustments*)[ctx adjustmentsForItem:item];
     assert(round.preset==7 && round.trimStartValue==start && round.trimEndValue==MIN(end,start+60) && maskState);
     assert(round.cropRect.size.width==round.cropRect.size.height);
     if(i==0){
       assert(round.cropRect.size.width==(saved?240:480));
       active->_jgPan.state=UIGestureRecognizerStateBegan;active->_jgPan->movement=CGPointMake(-25,0);
       [active jgMoveRound:active->_jgPan];
       assert([ctx adjustmentsForItem:item]==round);
       active->_jgPan.state=UIGestureRecognizerStateCancelled;
       [active jgMoveRound:active->_jgPan];
       assert(active->_jgCrop.origin.x==round.cropRect.origin.x);
       active->_jgPan.state=UIGestureRecognizerStateBegan;active->_jgPan->movement=CGPointMake(-25,0);
       [active jgMoveRound:active->_jgPan];
       [active jgCommitRoundCrop];
       Gallery*reopen=gallery(item,duration);[reopen _layoutPlayerView];
       assert(reopen->_jgCrop.origin.x>round.cropRect.origin.x);
       reopen->_jgReset.state=UIGestureRecognizerStateEnded;
       [reopen jgResetCrop:reopen->_jgReset];
       assert(reopen->_jgCrop.origin.x==round.cropRect.origin.x);
     }
     if(i%2){
       [ctx setAdjustments:make(19,22,2,CGRectMake(1,2,80,80)) forItem:item];
       assert(((TGVideoEditAdjustments*)[ctx adjustmentsForItem:item]).preset==7);
     }
     [gallery(other,90) jgToggleRound];
     Gallery *returned=gallery(item,duration);
     [returned jgToggleRound];
     assert(returned->_scrubberView.maximumLength==0 && returned->_scrubberView.trimStartValue==start && returned->_scrubberView.trimEndValue==end && returned->_coverScrubberView.trimStartValue==start && returned->_coverScrubberView.trimEndValue==end);
     assert([ctx adjustmentsForItem:item]==saved && !maskState);
     assert(!saved || (saved.preset==4 && saved.trimStartValue==start && saved.trimEndValue==(n==4?0:end) && saved.cropRect.origin.x==13));
     assert(((TGVideoEditAdjustments*)[ctx adjustmentsForItem:other]).preset==7);
     [gallery(other,90) jgToggleRound];
     assert(![ctx adjustmentsForItem:other] && !maskState);
   }
   assert(!seeks);
   printf("PASS case %d %.0f-%.0f original preset %d, 12 cycles with view reuse and interleaved item\n",n,start,end,saved.preset);
 }
 for(int i=0;i<2;i++) {
   [ctx setAdjustments:i?make(3,28,4,original):nil forItem:item];
   Gallery* g=gallery(item,45);[g jgToggleRound];
   [ctx setAdjustments:make(10,20,7,CGRectMake(40,70,200,200)) forItem:item];
   [ctx jgKeepRoundTrimForItem:item];
   for(int j=0;j<4;j++) {
     [g jgToggleRound];
     TGVideoEditAdjustments* value=(TGVideoEditAdjustments*)[ctx adjustmentsForItem:item];
     assert(value.trimStartValue==10 && value.trimEndValue==20 && g->_scrubberView.value==17);
     if(j%2)assert(value.preset==7 && value.cropRect.origin.y==70);
     else assert(value.preset==(i?4:0) && value.cropRect.origin.x==(i?13:0));
   }
   [g jgToggleRound];
 }
 assert(!seeks);
 printf("PASS manual trim 10..20 on video 45 s, new and pre-edited, return to 17 s without seek\n");
}
'''
 p.write_text(test)
 swiftlib=Path(shutil.which('swiftc')).resolve().parent.parent/'lib/swift/linux'
 sp.run(['clang','-fblocks','-L'+str(swiftlib),'-Wl,-rpath,'+str(swiftlib),'-lBlocksRuntime','-lm','-Wno-incomplete-implementation','-Wno-deprecated-objc-isa-usage','-Wno-objc-property-implementation','-Wno-protocol',str(p),'-lobjc','-o',tmp+'/video'],check=True)
 sp.run([tmp+'/video'],check=True)
