/**
 * 高质量对话样本 · 冷旭帆 × 黄景云（5 轮）
 *
 * 用途：
 *   - 众生探测仪「最近连接」在真实会话为空时的兜底展示；
 *   - 后续接入聊天主流程时的 NPC 语料基准。
 *
 * 写作约束（夜间值守第 4 步）：
 *   - 每条回复都必须推进关系，不做问答式对答；
 *   - 三种张力逐轮递进：试探 → 秘密 → 谎言 → 试探升级 → 半真半假；
 *   - 秘密与谎言均可在容器数据里被指认，不让读者靠猜。
 */

export const huangjingyunChat = {
  characterId: 'huangjingyun',
  name: '黄景云',
  status: 'online',
  rounds: [
    {
      turnId: 'hj-turn-1',
      tension: '试探',
      summary: '黄景云用“停电时你在哪”试探冷旭帆，冷旭帆给出了第一个可被拆穿的答案。',
      messages: [
        {
          id: 'hj-1',
          role: 'user',
          name: '冷旭帆',
          time: '23:41',
          text: '停电那七分钟，你在楼道里？',
        },
        {
          id: 'hj-2',
          role: 'ai',
          name: '黄景云',
          time: '23:41',
          text: '（粤语）我喺楼梯口。倒是你——天台的门是从里面反锁的，你怎么下来的？',
          action: '试探 · 用门锁细节反将一军',
        },
        {
          id: 'hj-3',
          role: 'user',
          name: '冷旭帆',
          time: '23:42',
          text: '我走的安全通道。',
        },
        {
          id: 'hj-4',
          role: 'ai',
          name: '黄景云',
          time: '23:42',
          text: '安全通道的灯是坏的。你刚才说“摸黑下来”，可你鞋底是干的。',
          action: '拆谎 · 气候与鞋底矛盾',
        },
      ],
    },
    {
      turnId: 'hj-turn-2',
      tension: '秘密',
      summary: '黄景云交出一半秘密（物资库的账），试图换取冷旭帆的沉默。',
      messages: [
        {
          id: 'hj-5',
          role: 'ai',
          name: '黄景云',
          time: '23:45',
          text: '行，我不问天台。307 的物资库少了三箱，账上写的是我哥的名字。',
        },
        {
          id: 'hj-6',
          role: 'user',
          name: '冷旭帆',
          time: '23:45',
          text: '你告诉我这个，是想让我替你瞒。',
        },
        {
          id: 'hj-7',
          role: 'ai',
          name: '黄景云',
          time: '23:46',
          text: '（笑了一下）不是瞒。是想知道——你今晚出现在七楼，到底是为了那三箱，还是为了我。',
          action: '秘密置换 · 把选择权推回对方',
        },
      ],
    },
    {
      turnId: 'hj-turn-3',
      tension: '谎言',
      summary: '冷旭帆追问粤语电话，黄景云用“我妈”掩护，但称呼出卖了他。',
      messages: [
        {
          id: 'hj-8',
          role: 'user',
          name: '冷旭帆',
          time: '23:50',
          text: '刚才那通电话，你叫的是“阿爸”，不是“妈”。',
        },
        {
          id: 'hj-9',
          role: 'ai',
          name: '黄景云',
          time: '23:50',
          text: '……我妈让我这么叫的。家里规矩多。',
        },
        {
          id: 'hj-10',
          role: 'user',
          name: '冷旭帆',
          time: '23:51',
          text: '你妈不会让你在停电的时候，报“307 物资已清点”。',
        },
        {
          id: 'hj-11',
          role: 'ai',
          name: '黄景云',
          time: '23:51',
          text: '（沉默三秒）你听见了多少？',
          action: '谎言被拆 · 反问收回主动权',
        },
      ],
    },
    {
      turnId: 'hj-turn-4',
      tension: '试探升级',
      summary: '门禁卡失踪，两人互相试探谁会先报备，谁先露出破绽。',
      messages: [
        {
          id: 'hj-12',
          role: 'ai',
          name: '黄景云',
          time: '23:55',
          text: '门禁卡不见了。你现在去报备，还是等我哥回来再说？',
        },
        {
          id: 'hj-13',
          role: 'user',
          name: '冷旭帆',
          time: '23:56',
          text: '你先回答：卡在你身上，还是在你哥那儿。',
        },
        {
          id: 'hj-14',
          role: 'ai',
          name: '黄景云',
          time: '23:56',
          text: '（把口袋翻出来）你自己看。空的。所以别拿我当台阶。',
          action: '试探升级 · 以动作自证并反压',
        },
      ],
    },
    {
      turnId: 'hj-turn-5',
      tension: '半真半假',
      summary: '两人各交出一部分真话，仍各自保留一条最关键的谎言。',
      messages: [
        {
          id: 'hj-15',
          role: 'user',
          name: '冷旭帆',
          time: '00:01',
          text: '天台那七分钟，我在等人。等谁，不能说。',
        },
        {
          id: 'hj-16',
          role: 'ai',
          name: '黄景云',
          time: '00:01',
          text: '我信“等人”这三个字。但你说“不能说”，不是不能说，是不想对我说。',
        },
        {
          id: 'hj-17',
          role: 'user',
          name: '冷旭帆',
          time: '00:02',
          text: '那三箱物资，我知道在哪。',
        },
        {
          id: 'hj-18',
          role: 'ai',
          name: '黄景云',
          time: '00:02',
          text: '（把烟按灭）那就看，明天早上谁先去开那扇门。',
          action: '半真半假 · 留下一句可验证的挑战',
        },
      ],
    },
  ],
}

/** 扁平化后的消息流，便于直接塞进聊天列表。 */
export const huangjingyunMessages = huangjingyunChat.rounds.flatMap(
  (round) => round.messages,
)

/** 最近一轮摘要，用于众生探测仪的「最近连接」条目。 */
export const huangjingyunRecent = {
  characterId: huangjingyunChat.characterId,
  name: huangjingyunChat.name,
  time: '00:02',
  excerpt: '（把烟按灭）那就看，明天早上谁先去开那扇门。',
}
