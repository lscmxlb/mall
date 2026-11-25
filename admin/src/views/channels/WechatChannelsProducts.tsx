import React from 'react';
import { mediaApi } from '../../services/mediaApi';
import ChannelProducts from './ChannelProducts';

const WechatChannelsProducts: React.FC = () => (
  <ChannelProducts
    label="视频号"
    permissionPrefix="media:wechat_channels"
    api={{
      listings: mediaApi.wechatChannelsListings,
      sync: mediaApi.wechatChannelsSync,
      onSale: mediaApi.wechatChannelsOnSale,
      offSale: mediaApi.wechatChannelsOffSale,
    }}
  />
);

export default WechatChannelsProducts;