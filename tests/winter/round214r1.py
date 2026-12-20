from pathlib import Path
import subprocess as sp,sys,tempfile
base=Path(sys.argv[1])/'submodules/LegacyComponents'
def body(text,name):
 a=text.index(name)
 return text[a:text.index('\n}',a)+2]
v=(base/'Sources/TGMediaPickerGalleryVideoItemView.m').read_text()
ctx=(base/'Sources/TGMediaEditingContext.m').read_text()
h=(base/'PublicHeaders/LegacyComponents/TGVideoEditAdjustments.h').read_text()
enum=h[h.index('typedef enum'):h.index('@interface')]
view='\n'.join(body(v,k) for k in ['- (void)_layoutPlayerView\n','- (void)_layoutPlayerViewWithCropRect:', '- (void)jgToggleRound\n'])
toggle=body(ctx,'- (void)jgSetRoundAdjustments:')
write=body(ctx,'- (void)setAdjustments:')
assert '_playerWrapperView.layer.mask = nil;' in body(v,'- (void)prepareForRecycle')
assert '_playerWrapperView.layer.mask = nil;' in body(v,'- (void)setItem:(TGMediaPickerGalleryVideoItem *)item')
src=r'''
#include <stdbool.h>
#include <stdio.h>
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
@interface NSString:NSObject @end
@protocol TGMediaEditableItem <NSObject>
@property(readonly) NSString *uniqueIdentifier;
@end
@protocol TGMediaEditAdjustments <NSObject>
-(bool)cropAppliedForAvatar:(bool)b;
-(bool)isCropEqualWith:(id)o;
@end
@interface NSNull:NSObject
+(id)null;
@end
@interface NSNumber:NSObject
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
 NSMutableDictionary *_jgRoundOriginals,*_adjustments;
 Pipe *_cropPipe,*_adjustmentsPipe;
}
@property(readonly) bool jgRoundVideoAllowed;
-(NSString*)_contextualIdForItemId:(NSString*)key;
-(NSObject<TGMediaEditAdjustments> *)adjustmentsForItem:(NSObject<TGMediaEditableItem> *)item;
-(void)setAdjustments:(NSObject<TGMediaEditAdjustments> *)a forItem:(NSObject<TGMediaEditableItem> *)item;
''' + next(x for x in (base/'PublicHeaders/LegacyComponents/TGMediaEditingContext.h').read_text().splitlines() if 'jgSetRoundAdjustments:' in x) + r'''
@end
@interface View:NSObject <TGMediaEditableItem> {
@public Context *ctx; NSString *key; double startVal,endVal,cap;
}
@property(readonly) Context *editingContext;
@property(readonly) id<TGMediaEditableItem> editableMediaItem;
@property(readonly) View *asset,*layer;
@property(readonly) CGSize originalSize;
@property CGRect frame,bounds;
@property CGPoint center;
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
@interface Gallery:NSObject {
@public View *it,*_playerView,*_playerWrapperView,*_imageView,*_videoView,*_paintingImageView,*_containerView,*_playerContainerView,*_contentWrapperView,*_contentView,*_entitiesView,*_scrubberView,*_coverScrubberView,*_editableItemVariable;
 CGSize _videoDimensions;
 double _videoDuration;
}
@property(readonly) View *item;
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
 test=src.replace(write,sink).replace('@implementation Gallery','''@implementation Gallery
-(View*)item{return it;}
-(bool)itemIsLivePhoto{return false;}
-(void)updatePlayerRange:(double)e{}
-(void)_seekToPosition:(double)p manual:(bool)b{}
-(id)editableMediaItem{return it;}
-(CGRect)frame{return CGRectMake(0,0,320,480);}
''') + r'''
extern id class_createInstance(Class c,unsigned long extra);
@implementation NSObject
+(id)alloc{return class_createInstance(self,0);}
-(id)init{return self;}
+(Class)class{return self;}

-(bool)isKindOfClass:(Class)c{return c==[TGVideoEditAdjustments class];}
@end
@implementation NSString @end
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
static id maskState;
@implementation View
-(double)trimStartValue{return startVal;}
-(double)trimEndValue{return endVal;}
-(double)maximumLength{return cap;}
-(void)setTrimStartValue:(double)x{startVal=x;}
-(void)setTrimEndValue:(double)x{endVal=x;}
-(void)setMaximumLength:(double)x{cap=x;}
-(void)setValue:(double)x{}
-(void)setTrimApplied:(bool)b{}
-(void)_layoutTrimCurtainViews{}
-(Context*)editingContext{return ctx;}
-(NSString*)uniqueIdentifier{return key;}
-(id<TGMediaEditableItem>)editableMediaItem{return self;}
-(View*)asset{return self;}
-(CGSize)originalSize{return CGSizeMake(640,480);}
-(View*)layer{return self;}
-(void)setFrame:(CGRect)r{}
-(CGRect)bounds{return CGRectMake(0,0,320,480);}
-(void)setMask:(id)m{maskState=m;}
+(id)layer{return [View alloc];}
-(void)setPath:(id)p{}
+(View*)bezierPathWithOvalInRect:(CGRect)r{return nil;}
+(CGSize)fittedContentSize:(CGRect)r orientation:(int)o originalSize:(CGSize)s{return s;}
+(CGRect)fittedCropRect:(CGRect)r originalSize:(CGSize)s keepOriginalSize:(bool)b{return r;}
+(id)single:(id)v{return v;}
@end
static Gallery* gallery(View*it,double duration){
 Gallery*g=[Gallery alloc];g->it=it;g->_scrubberView=[View alloc];g->_coverScrubberView=[View alloc];g->_videoDuration=duration;g->_videoDimensions=CGSizeMake(640,480);g->_playerWrapperView=[View alloc];return g;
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
     [gallery(item,duration) jgToggleRound];
     TGVideoEditAdjustments *round=(TGVideoEditAdjustments*)[ctx adjustmentsForItem:item];
     assert(round.preset==7 && round.trimStartValue==start && round.trimEndValue==MIN(end,start+60) && maskState);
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
   printf("PASS case %d %.0f-%.0f original preset %d, 12 cycles with view reuse and interleaved item\n",n,start,end,saved.preset);
 }
}
'''
 p.write_text(test)
 sp.run(['clang','-fblocks','-Wno-incomplete-implementation','-Wno-objc-property-implementation','-Wno-protocol',str(p),'-lobjc','-o',tmp+'/video'],check=True)
 sp.run([tmp+'/video'],check=True)
