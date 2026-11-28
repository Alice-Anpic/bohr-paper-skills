# 双语对照 · Bilingual

segments: 15 · translated: 13/13 · metadata: 2 · issues: 0


## Language Understanding

**[s0001]** p1 · bbox [89.0, 130.8, 492.7, 423.2]

> Jacob Devlin Ming-Wei Chang Kenton Lee Kristina Toutanova Google AI Language {jacobdevlin,mingweichang,kentonl,kristout}@google.com We introduce a new language representa- tion model called BERT, which stands for Bidirectional Encoder Representations from Transformers. Unlike recent language representation models (Peters et al., 2018a; Radford et al., 2018), BERT is designed to pre-train deep bidirectional representations from unlabeled text by jointly conditioning on both left and right context in all layers. As a result, the pre-trained BERT model can be fine-tuned with just one additional output layer to create state-of-the-art models for a wide range of tasks, such as question answering and language inference, without substantial task-specific architecture modifications.

Jacob Devlin、Ming-Wei Chang、Kenton Lee、Kristina Toutanova，Google AI Language，{jacobdevlin,mingweichang,kentonl,kristout}@google.com。我们提出一种新的语言表示模型，称为 BERT，它是基于 Transformer 的双向编码器表示（Bidirectional Encoder Representations from Transformers）的缩写。与近来的语言表示模型(Peters et al., 2018a; Radford et al., 2018)不同，BERT 的设计目标是在所有层中同时以左侧和右侧上下文为条件，从无标注文本中预训练深层双向表示。因此，只需增加一个额外的输出层对预训练好的 BERT 模型进行微调，即可为问答、语言推断等广泛任务构建当时的最优模型，而无需对架构做实质性的任务特定修改。


## arXiv:1810.04805v2 [cs.CL] 24 May 2019

**[s0002]** p1 · bbox [89.0, 429.3, 273.3, 546.8]

> BERT is conceptually simple and empirically powerful. It obtains new state-of-the-art results on eleven natural language processing tasks, including pushing the GLUE score to 80.5% (7.7% point absolute improvement), MultiNLI accuracy to 86.7% (4.6% absolute improvement), SQuAD v1.1 question answering Test F1 to 93.2 (1.5 point absolute improvement) and SQuAD v2.0 Test F1 to 83.1 (5.1 point absolute improvement).

BERT 在概念上简单，在实证上有力。它在十一项自然语言处理任务上取得了新的最优结果，包括将 GLUE 分数提升至 80.5%（绝对提升 7.7% 个百分点）、将 MultiNLI 准确率提升至 86.7%（绝对提升 4.6%）、将 SQuAD v1.1 问答测试 F1 提升至 93.2（绝对提升 1.5 个百分点）、将 SQuAD v2.0 测试 F1 提升至 83.1（绝对提升 5.1 个百分点）。


## 1 Introduction

**[s0003]** p1 · bbox [72.0, 578.6, 290.3, 765.6]

> Language model pre-training has been shown to be effective for improving many natural language processing tasks (Dai and Le, 2015; Peters et al., 2018a; Radford et al., 2018; Howard and Ruder, 2018). These include sentence-level tasks such as natural language inference (Bowman et al., 2015; Williams et al., 2018) and paraphrasing (Dolan and Brockett, 2005), which aim to predict the re-lationships between sentences by analyzing them holistically, as well as token-level tasks such as named entity recognition and question answering, where models are required to produce fine-grained output at the token level (Tjong Kim Sang and De Meulder, 2003; Rajpurkar et al., 2016).

语言模型预训练已被证明能够有效改善许多自然语言处理任务(Dai and Le, 2015; Peters et al., 2018a; Radford et al., 2018; Howard and Ruder, 2018)。这些任务既包括句子级任务，如自然语言推断(Bowman et al., 2015; Williams et al., 2018)与复述判别(Dolan and Brockett, 2005)，其目标是通过整体分析句子来预测句子之间的关系；也包括词元级任务，如命名实体识别与问答，其中模型需要在词元级别给出细粒度输出(Tjong Kim Sang and De Meulder, 2003; Rajpurkar et al., 2016)。

**[s0004]** p1 · bbox [72.0, 65.5, 525.5, 765.6]

> There are two existing strategies for applying pre-trained language representations to downstream tasks: feature-based and fine-tuning. The feature-based approach, such as ELMo (Peters et al., 2018a), uses task-specific architectures that include the pre-trained representations as additional features. The fine-tuning approach, such as the Generative Pre-trained Transformer (OpenAI GPT) (Radford et al., 2018), introduces minimal task-specific parameters, and is trained on the downstream tasks by simply fine-tuning all pre-trained parameters. The two approaches share the same objective function during pre-training, where they use unidirectional language models to learn general language representations. We argue that current techniques restrict the power of the pre-trained representations, espe-cially for the fine-tuning approaches. The major limitation is that standard language models are unidirectional, and this limits the choice of architectures that can be used during pre-training. For example, in OpenAI GPT, the authors use a left-to-right architecture, where every token can only attend to previous tokens in the self-attention layers of the Transformer (Vaswani et al., 2017). Such re-strictions are sub-optimal for sentence-level tasks, and could be very harmful when applying fine-tuning based approaches to token-level tasks such as question answering, where it is crucial to incor-porate context from both directions. In this paper, we improve the fine-tuning based approaches by proposing BERT: Bidirectional Encoder Representations BERT alleviates the previously mentioned unidi-rectionality constraint by using a “masked language model” (MLM) pre-training objective, in-spired by the Cloze task (Taylor, 1953). The masked language model randomly masks some of the tokens from the input, and the objective is to predict the original vocabulary id of the masked word based only on its context. Unlike left-to-right language model pre-training, the MLM objective enables the representation to fuse the left and the right context, which allows us to pre-train a deep bidirectional Transformer. In addi-tion to the masked language model, we also use a “next sentence prediction” task that jointly pre-trains text-pair representations. The contributions of our paper are as follows:

将预训练好的语言表示应用到下游任务，现有两种策略：基于特征的做法与微调的做法。基于特征的做法（例如 ELMo(Peters et al., 2018a)）使用任务特定的架构，把预训练表示作为额外特征一并输入。微调的做法（例如生成式预训练 Transformer（OpenAI GPT）(Radford et al., 2018)）只引入极少的任务特定参数，并通过对全部预训练参数做微调来训练下游任务。这两种做法在预训练阶段共享同一目标函数，即都使用单向语言模型来学习通用的语言表示。我们认为，现有技术限制了预训练表示的威力，对微调类做法尤其如此。主要限制在于：标准语言模型是单向的，这限制了预训练阶段可采用的架构选择。例如在 OpenAI GPT 中，作者采用从左到右的架构，每个词元在 Transformer(Vaswani et al., 2017)的自注意力层中只能关注其之前的词元。这类限制对句子级任务是次优的，而将基于微调的做法用于问答这类词元级任务时可能极为有害，因为此时必须同时融合两个方向的上下文。本文通过提出 BERT 来改进基于微调的做法：BERT 即双向编码器表示。BERT 采用一种“掩码语言模型”（masked language model，MLM）预训练目标缓解了前述的单向性约束，该目标受完形填空任务启发(Taylor, 1953)。掩码语言模型随机遮蔽输入中的部分词元，目标是仅依据上下文预测被遮蔽词的原始词表编号。与从左到右的语言模型预训练不同，MLM 目标使表示能够融合左侧与右侧上下文，从而允许我们预训练一个深层的双向 Transformer。除掩码语言模型之外，我们还使用“下一句预测”任务来联合预训练文本对表示。本文的贡献如下：

**[s0005]** p2 · bbox [74.1, 194.4, 290.3, 313.7]

> • We demonstrate the importance of bidirectional pre-training for language representations. Unlike Radford et al. (2018), which uses unidirectional language models for pre-training, BERT uses masked language models to enable pre-trained deep bidirectional representations. This is also in contrast to Peters et al. (2018a), which uses a shallow concatenation of independently trained left-to-right and right-to-left LMs.

• 我们证明了双向预训练对语言表示的重要性。与使用单向语言模型做预训练的 Radford et al. (2018) 不同，BERT 使用掩码语言模型来实现预训练好的深层双向表示。这也与 Peters et al. (2018a) 形成对照——后者使用的是独立训练的从左到右与从右到左语言模型的浅层拼接。

**[s0006]** p2 · bbox [74.1, 324.5, 290.3, 416.7]

> • We show that pre-trained representations reduce the need for many heavily-engineered task-specific architectures. BERT is the first fine-tuning based representation model that achieves state-of-the-art performance on a large suite of sentence-level and token-level tasks, outper-forming many task-specific architectures.

• 我们表明，预训练表示降低了对大量重度工程化任务特定架构的需求。BERT 是首个基于微调的表示模型，在一大批句子级与词元级任务上取得最优性能，超过许多任务特定架构。

**[s0007]** p2 · bbox [74.1, 427.5, 290.3, 479.0]

> • BERT advances the state of the art for eleven NLP tasks. The code and pre-trained models are available at https://github.com/ google-research/bert.

• BERT 在十一项自然语言处理任务上推进了最优水平。代码与预训练模型发布于 https://github.com/google-research/bert。


## 2 Related Work

**[s0008]** p2 · bbox [72.0, 512.0, 290.3, 550.0]

> There is a long history of pre-training general language representations, and we briefly review the most widely-used approaches in this section.

通用语言表示的预训练有着很长的历史，本节简要回顾其中使用最广泛的做法。


## 2.1 Unsupervised Feature-based Approaches

**[s0009]** p2 · bbox [72.0, 578.6, 290.3, 765.6]

> Learning widely applicable representations of words has been an active area of research for decades, including non-neural (Brown et al., 1992; Ando and Zhang, 2005; Blitzer et al., 2006) and neural (Mikolov et al., 2013; Pennington et al., 2014) methods. Pre-trained word embeddings are an integral part of modern NLP systems, of-fering significant improvements over embeddings learned from scratch (Turian et al., 2010). To pre-train word embedding vectors, left-to-right language modeling objectives have been used (Mnih and Hinton, 2009), as well as objectives to dis-criminate correct from incorrect words in left and right context (Mikolov et al., 2013).

学习具有广泛适用性的词表示数十年来一直是活跃的研究领域，既包括非神经方法(Brown et al., 1992; Ando and Zhang, 2005; Blitzer et al., 2006)，也包括神经方法(Mikolov et al., 2013; Pennington et al., 2014)。预训练词嵌入是现代自然语言处理系统不可分割的一部分，相较从零训练的嵌入带来了显著改进(Turian et al., 2010)。为预训练词嵌入向量，研究者使用了从左到右的语言建模目标(Mnih and Hinton, 2009)，以及区分左右上下文中正确词与错误词的目标(Mikolov et al., 2013)。

**[s0010]** p2 · bbox [307.3, 65.5, 525.5, 511.7]

> These approaches have been generalized to coarser granularities, such as sentence embeddings (Kiros et al., 2015; Logeswaran and Lee, 2018) or paragraph embeddings (Le and Mikolov, 2014). To train sentence representations, prior work has used objectives to rank candidate next sentences (Jernite et al., 2017; Logeswaran and Lee, 2018), left-to-right generation of next sentence words given a representation of the previous sentence (Kiros et al., 2015), or denoising auto-encoder derived objectives (Hill et al., 2016). ELMo and its predecessor (Peters et al., 2017, 2018a) generalize traditional word embedding research along a different dimension. They extract context-sensitive features from a left-to-right and a right-to-left language model. The contextual representation of each token is the concatenation of the left-to-right and right-to-left representations. When integrating contextual word embeddings with existing task-specific architectures, ELMo advances the state of the art for several major NLP benchmarks (Peters et al., 2018a) including question answering (Rajpurkar et al., 2016), sentiment analysis (Socher et al., 2013), and named entity recognition (Tjong Kim Sang and De Meulder, 2003). Melamud et al. (2016) proposed learning contextual representations through a task to predict a single word from both left and right context using LSTMs. Similar to ELMo, their model is feature-based and not deeply bidirectional. Fedus et al. (2018) shows that the cloze task can be used to improve the robustness of text generation models.

这些做法已被推广到更粗的粒度，例如句子嵌入(Kiros et al., 2015; Logeswaran and Lee, 2018)或段落嵌入(Le and Mikolov, 2014)。为训练句子表示，先前工作使用的目标包括：对候选下一句排序(Jernite et al., 2017; Logeswaran and Lee, 2018)、在给定上一句表示的条件下从左到右生成下一句的词(Kiros et al., 2015)，或由去噪自编码器导出的目标(Hill et al., 2016)。ELMo 及其前身(Peters et al., 2017, 2018a)沿另一维度推广了传统的词嵌入研究：它们从从左到右与从右到左的语言模型中提取上下文敏感的特征。每个词元的上下文表示是这两个方向表示的拼接。当把上下文化词嵌入与现有的任务特定架构结合时，ELMo 在若干重要自然语言处理基准上推进了最优水平(Peters et al., 2018a)，包括问答(Rajpurkar et al., 2016)、情感分析(Socher et al., 2013)与命名实体识别(Tjong Kim Sang and De Meulder, 2003)。Melamud et al. (2016) 提出用 LSTM 通过“从左右两侧上下文预测单个词”的任务来学习上下文表示。与 ELMo 类似，其模型是基于特征的，而非深度双向的。Fedus et al. (2018) 表明完形填空任务可用于提升文本生成模型的稳健性。


## 2.2 Unsupervised Fine-tuning Approaches

**[s0011]** p2 · bbox [307.3, 549.8, 525.5, 765.6]

> As with the feature-based approaches, the first works in this direction only pre-trained word embedding parameters from unlabeled text (Col-lobert and Weston, 2008). More recently, sentence or document encoders which produce contextual token representations have been pre-trained from unlabeled text and fine-tuned for a supervised downstream task (Dai and Le, 2015; Howard and Ruder, 2018; Radford et al., 2018). The advantage of these approaches is that few parameters need to be learned from scratch. At least partly due to this advantage, OpenAI GPT (Radford et al., 2018) achieved previously state-of-the-art results on many sentence-level tasks from the GLUE benchmark (Wang et al., 2018a). Left-to-right language model-

与基于特征的做法相似，这一方向最早的工作只从无标注文本中预训练词嵌入参数(Collobert and Weston, 2008)。更晚近的工作从无标注文本中预训练能够产生上下文词元表示的句子或文档编码器，再针对有监督的下游任务进行微调(Dai and Le, 2015; Howard and Ruder, 2018; Radford et al., 2018)。这些做法的优势在于需要从零学习的参数很少。至少部分由于这一优势，OpenAI GPT(Radford et al., 2018)在 GLUE 基准(Wang et al., 2018a)的许多句子级任务上取得了此前的最优结果。从左到右的语言模型

**[s0012]** p3 · bbox [72.0, 259.1, 525.5, 316.8]

> Figure 1: Overall pre-training and fine-tuning procedures for BERT. Apart from output layers, the same architectures are used in both pre-training and fine-tuning. The same pre-trained model parameters are used to initialize models for different downstream tasks. During fine-tuning, all parameters are fine-tuned. [CLS] is a special symbol added in front of every input example, and [SEP] is a special separator token (e.g. separating ques-tions/answers).

图 1：BERT 的总体预训练与微调流程。除输出层外，预训练与微调使用相同的架构。同一个预训练好的模型参数被用来初始化面向不同下游任务的模型。微调时全部参数都参与微调。[CLS] 是加在每个输入样例之前的特殊符号，[SEP] 是特殊的分隔词元（例如分隔问题与答案）。


## 2.3 Transfer Learning from Supervised Data

**[s0013]** p3 · bbox [72.0, 409.5, 290.3, 528.8]

> There has also been work showing effective transfer from supervised tasks with large datasets, such as natural language inference (Conneau et al., 2017) and machine translation (McCann et al., 2017). Computer vision research has also demon-strated the importance of transfer learning from large pre-trained models, where an effective recipe is to fine-tune models pre-trained with Ima-geNet (Deng et al., 2009; Yosinski et al., 2014).

也有工作表明，可以从带大规模数据的有监督任务中实现有效迁移，例如自然语言推断(Conneau et al., 2017)与机器翻译(McCann et al., 2017)。计算机视觉研究同样证明了从大型预训练模型进行迁移学习的重要性，其中一种有效的做法是用 ImageNet 预训练的模型进行微调(Deng et al., 2009; Yosinski et al., 2014)。


## 3 BERT

**[s0014]** p3 · bbox [72.0, 377.3, 525.5, 765.6]

> We introduce BERT and its detailed implementation in this section. There are two steps in our framework: pre-training and fine-tuning. During pre-training, the model is trained on unlabeled data over different pre-training tasks. For fine-tuning, the BERT model is first initialized with the pre-trained parameters, and all of the parameters are fine-tuned using labeled data from the downstream tasks. Each downstream task has sep-arate fine-tuned models, even though they are initialized with the same pre-trained parameters. The question-answering example in Figure 1 will serve as a running example for this section. A distinctive feature of BERT is its unified architecture across different tasks. There is mini- Model Architecture BERT’s model architecture is a multi-layer bidirectional Transformer encoder based on the original implementation de-scribed in Vaswani et al. (2017) and released in the tensor2tensor library.^{1} Because the use of Transformers has become common and our implementation is almost identical to the original, we will omit an exhaustive background descrip-tion of the model architecture and refer readers to Vaswani et al. (2017) as well as excellent guides such as “The Annotated Transformer.”^{2} In this work, we denote the number of layers (i.e., Transformer blocks) as L, the hidden size as H, and the number of self-attention heads as A.^{3} We primarily report results on two model sizes: BERT_{BASE} (L=12, H=768, A=12, Total Parameters=110M) and BERT_{LARGE} (L=24, H=1024, A=16, Total Parameters=340M). BERT_{BASE} was chosen to have the same model size as OpenAI GPT for comparison purposes. Critically, however, the BERT Transformer uses bidirectional self-attention, while the GPT Transformer uses constrained self-attention where every token can only attend to context to its left.^{4}

本节介绍 BERT 及其详细实现。我们的框架包含两个步骤：预训练与微调。预训练阶段，模型在无标注数据上通过不同的预训练任务进行训练。微调阶段，先用预训练参数初始化 BERT 模型，再用下游任务的标注数据对全部参数进行微调。每个下游任务都有各自微调后的模型，尽管它们都由同一个预训练参数初始化。图 1 中的问答示例将作为本节贯穿使用的例子。BERT 的一个显著特点是它在不同任务间采用统一架构。这里有一点小区别：模型架构 BERT 的模型架构是多层双向 Transformer 编码器，基于 Vaswani et al. (2017) 描述的原始实现，并在 tensor2tensor 库中发布^{1}。由于 Transformer 的使用已很常见且我们的实现与原始版本几乎一致，我们将略去对模型架构的详尽背景描述，请读者参阅 Vaswani et al. (2017) 以及诸如“The Annotated Transformer”这类优秀指南^{2}。本工作中，我们把层数（即 Transformer 块数）记为 L，隐藏层大小记为 H，自注意力头数记为 A^{3}。我们主要报告两种模型规模的结果：BERT_{BASE}（L=12, H=768, A=12, Total Parameters=110M）与 BERT_{LARGE}（L=24, H=1024, A=16, Total Parameters=340M）。为使比较公平，BERT_{BASE} 被选为与 OpenAI GPT 相同的模型规模。但关键在于，BERT 的 Transformer 使用双向自注意力，而 GPT 的 Transformer 使用受约束的自注意力，每个词元只能关注其左侧上下文^{4}。

**[s0015]** p3 · bbox [307.3, 712.0, 525.5, 765.1]

> ^{1}https://github.com/tensorflow/tensor2tensor ^{2}http://nlp.seas.harvard.edu/2018/04/03/attention.html ^{3}In all cases we set the feed-forward/filter size to be 4H, i.e., 3072 for the H = 768 and 4096 for the H = 1024. ^{4}We note that in the literature the bidirectional Trans-

^{1}https://github.com/tensorflow/tensor2tensor ^{2}http://nlp.seas.harvard.edu/2018/04/03/attention.html ^{3}In all cases we set the feed-forward/filter size to be 4H, i.e., 3072 for the H = 768 and 4096 for the H = 1024. ^{4}We note that in the literature the bidirectional Trans-
