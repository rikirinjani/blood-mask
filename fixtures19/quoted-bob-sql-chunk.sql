USE `synthetic`;
CREATE TABLE `t` (`name` varchar(50) COLLATE utf8mb4_bin, `doc` text) ENGINE=InnoDB;
INSERT INTO `t` VALUES ('Bob O\'Example','{"sql":"insert into m values (\'Bob O\\\\\'Example\')"}');
