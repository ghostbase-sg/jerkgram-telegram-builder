#import <Foundation/Foundation.h>
#import "bridge.h"
#import "arithmetic.h"
@interface JG2Arithmetic : NSObject
+ (int32_t)apply:(int32_t)x;
@end
@implementation JG2Arithmetic
+ (int32_t)apply:(int32_t)x {
    return jg_cpp_value(jg_c_value(x)) + 1;
}
@end
int32_t jg_native_value(int32_t x) { return [JG2Arithmetic apply:x]; }
